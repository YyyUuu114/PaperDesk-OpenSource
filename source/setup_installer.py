"""First-install and explicit existing-install upgrade GUI/CLI."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import queue
import shutil
import stat
import subprocess
import sys
import threading
import uuid
from zipfile import ZipFile, BadZipFile

from update_core import BOOTSTRAP_PATH, current_install, inspect_package, install_update, UpdateError
from version import VERSION

DEFAULT_INSTALL_DIR = r'D:\Applications\PaperDesk'


class AlreadyInstalled(UpdateError):
    pass


def bundled_package():
    if getattr(sys,'frozen',False):
        path=Path(sys._MEIPASS)/'payload.zip'
    else:
        value=os.environ.get('PAPERDESK_INSTALL_PACKAGE','')
        if not value:
            raise UpdateError('开发模式请设置 PAPERDESK_INSTALL_PACKAGE 指向已构建的便携 ZIP。')
        path=Path(value)
    if not path.is_file():
        raise UpdateError('安装器缺少 payload.zip，请重新下载完整安装器。')
    return path


def _bootstrap_record(package, info):
    root=f"PaperDesk-{info['version']}-windows-x64-portable"
    try:
        with ZipFile(package) as archive:
            manifest=json.loads(archive.read(root+'/release-manifest.json'))
            archive.getinfo(root+'/'+BOOTSTRAP_PATH)
        records=[record for record in manifest['portable_files'] if record['path']==BOOTSTRAP_PATH]
    except (OSError,BadZipFile,KeyError,TypeError,ValueError):
        raise UpdateError('安装包缺少稳定启动器或安装包已改变，请重新下载安装器。') from None
    if len(records)!=1 or not 2<=records[0]['size']<=64*1024*1024:
        raise UpdateError('安装包缺少稳定启动器，请使用新的基线安装器。')
    return records[0]


def _copy_bootstrap(root, installed, expected):
    source=root/'versions'/installed['version']/BOOTSTRAP_PATH
    for path in [source,*source.parents]:
        info=path.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info,'st_file_attributes',0)&0x400:
            raise UpdateError('稳定启动器路径不能包含符号链接或联接点。')
        if path==root:
            break
    target=root/'PaperDesk.exe'
    temporary=root/f'.PaperDesk-bootstrap-{uuid.uuid4().hex}.tmp'
    if target.exists():
        raise UpdateError('安装目录已有固定入口，本安装器不会覆盖它。')
    try:
        digest=hashlib.sha256()
        size=0
        with source.open('rb') as incoming, temporary.open('xb') as outgoing:
            while chunk:=incoming.read(1024*1024):
                digest.update(chunk)
                size+=len(chunk)
                outgoing.write(chunk)
            outgoing.flush()
            os.fsync(outgoing.fileno())
        if size!=expected['size'] or digest.hexdigest()!=expected['sha256'].lower():
            raise UpdateError('稳定启动器校验失败，未创建固定入口。')
        if target.exists():
            raise UpdateError('安装目录已出现固定入口，本安装器不会覆盖它。')
        # Windows rename is atomic and fails if another process created target.
        temporary.rename(target)
    finally:
        if temporary.exists():
            temporary.unlink()
    return target


_SHORTCUT_SCRIPT = r'''
$ErrorActionPreference = 'Stop'
$desktop = [Environment]::GetFolderPath('Desktop')
if (-not $desktop) { throw 'Desktop folder is unavailable.' }
$destination = Join-Path $desktop 'PaperDesk.lnk'
$shell = New-Object -ComObject WScript.Shell
if (Test-Path -LiteralPath $destination) {
    $link = $shell.CreateShortcut($destination)
    $icon = $link.IconLocation -replace ',\s*0$', ''
    $versions = Join-Path $env:PAPERDESK_SHORTCUT_DIRECTORY 'versions'
    $legacy = '^' + [regex]::Escape($versions) + '\\\d+\.\d+\.\d+\\app\\PaperDesk\\_internal\\assets\\paperdesk\.ico$'
    if ($link.TargetPath -eq $env:PAPERDESK_SHORTCUT_TARGET -and $icon -match $legacy) {
        $link.IconLocation = $env:PAPERDESK_SHORTCUT_TARGET + ',0'
        $link.Save()
        @{created=$false; reason='icon_updated'; path=$destination} | ConvertTo-Json -Compress
        exit 0
    }
    @{created=$false; reason='exists'; path=$destination} | ConvertTo-Json -Compress
    exit 0
}
$temporary = Join-Path $desktop ('.PaperDesk-' + [guid]::NewGuid().ToString('N') + '.lnk')
try {
    $shortcut = $shell.CreateShortcut($temporary)
    $shortcut.TargetPath = $env:PAPERDESK_SHORTCUT_TARGET
    $shortcut.WorkingDirectory = $env:PAPERDESK_SHORTCUT_DIRECTORY
    $shortcut.Description = 'PaperDesk PDF editor'
    $shortcut.IconLocation = $env:PAPERDESK_SHORTCUT_TARGET + ',0'
    $shortcut.Save()
    [System.IO.File]::Move($temporary,$destination)
    @{created=$true; path=$destination} | ConvertTo-Json -Compress
} finally {
    if (Test-Path -LiteralPath $temporary) { Remove-Item -LiteralPath $temporary -Force }
}
'''


def create_desktop_shortcut(launcher):
    if os.name!='nt':
        raise UpdateError('桌面快捷方式仅支持 Windows。')
    pwsh=shutil.which('pwsh')
    if not pwsh:
        candidate=Path(os.environ.get('LOCALAPPDATA',''))/'Programs/PowerShell/7.6.4/pwsh.exe'
        if candidate.is_file():
            pwsh=str(candidate)
    if not pwsh:
        raise UpdateError('未找到 PowerShell 7；程序已安装，可手动为固定入口创建快捷方式。')
    environment=dict(os.environ,PAPERDESK_SHORTCUT_TARGET=str(launcher),
                     PAPERDESK_SHORTCUT_DIRECTORY=str(Path(launcher).parent))
    try:
        result=subprocess.run([pwsh,'-NoProfile','-NonInteractive','-Command',_SHORTCUT_SCRIPT],
            env=environment,capture_output=True,text=True,encoding='utf-8',timeout=20,
            creationflags=subprocess.CREATE_NO_WINDOW)
        value=json.loads(result.stdout) if result.returncode==0 else None
        if not isinstance(value,dict) or type(value.get('created')) is not bool:
            raise ValueError
        return value
    except (OSError,subprocess.SubprocessError,ValueError):
        raise UpdateError('程序已安装，但无法创建桌面快捷方式；现有快捷方式未被覆盖。') from None


def _start_stable(launcher,root):
    environment=dict(os.environ,PAPERDESK_INSTALL_ROOT=str(root),PYINSTALLER_RESET_ENVIRONMENT='1')
    if os.name=='nt' and getattr(sys,'frozen',False):
        import ctypes
        ctypes.windll.kernel32.SetDllDirectoryW(None)
    subprocess.Popen([str(launcher)],cwd=str(root),env=environment,
                     creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)


def install_baseline(package, install_dir, *, launch=False, shortcut=False, progress=None):
    root=Path(os.path.abspath(os.fspath(install_dir)))
    existing=current_install(root)
    if existing is not None:
        raise AlreadyInstalled(f"此目录已安装 PaperDesk {existing['version']}。请从程序内检查更新，不要重新覆盖基线。")
    if root.exists() and (not root.is_dir() or any(root.iterdir())):
        raise UpdateError('首次安装请选择空目录，安装器不会覆盖已有文件。')
    notify=progress or (lambda *_:None)
    notify(5,'正在核验安装包与 SHA-256…')
    info=inspect_package(package,installer_version=VERSION)
    record=_bootstrap_record(package,info)
    notify(20,'正在安装版本文件…')
    installed=install_update(package,root,installer_version=VERSION)
    notify(85,'正在创建固定启动入口…')
    try:
        launcher=_copy_bootstrap(root,installed,record)
    except (OSError,UpdateError) as error:
        raise UpdateError('程序版本文件已安装，但固定入口未完成。可直接启动 '+
                          installed['executable']+'。原因：'+str(error)) from None
    return _finish_install(installed, root, launcher, launch, shortcut, notify)


def upgrade_installation(package, install_dir, *, launch=False, shortcut=False, progress=None):
    root=Path(os.path.abspath(os.fspath(install_dir)))
    notify=progress or (lambda *_:None)
    notify(10,'正在核验升级包并迁移固定启动入口…')
    installed=install_update(package,root,upgrade_existing=True,installer_version=VERSION)
    return _finish_install(installed, root, root/'PaperDesk.exe', launch, shortcut, notify)


def _finish_install(installed, root, launcher, launch, shortcut, notify):
    result={'ok':True,'installed':True,'version':installed['version'],'install_root':str(root),
            'launcher':str(launcher),'target':installed['executable'],'launched':False,
            'shortcut':{'created':False,'reason':'not_requested'},'warnings':[]}
    if 'launcher_backup' in installed:
        result['launcher_backup']=installed['launcher_backup']
    if shortcut:
        notify(92,'正在创建桌面快捷方式…')
        try:
            result['shortcut']=create_desktop_shortcut(launcher)
            if result['shortcut'].get('reason')=='exists':
                result['warnings'].append('桌面已有 PaperDesk 快捷方式，已保留原文件。')
        except UpdateError as error:
            result['warnings'].append(str(error))
    if launch:
        try:
            _start_stable(launcher,root)
            result['launched']=True
        except OSError:
            result['warnings'].append('安装已完成，未能自动启动。请打开安装目录中的 PaperDesk.exe。')
    notify(100,'安装完成。后续更新请在 PaperDesk 内执行。')
    return result


def _write_report(path,value):
    if path:
        report=Path(path)
        report.parent.mkdir(parents=True,exist_ok=True)
        report.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')


def gui(package=None, *, diagnostic_report=None):
    import tkinter as tk
    from tkinter import ttk, filedialog
    root=tk.Tk()
    if diagnostic_report is not None:
        root.withdraw()
    root.title('安装 PaperDesk')
    asset_root = Path(sys._MEIPASS) if getattr(sys,'frozen',False) else Path(__file__).resolve().parents[1]
    icon = asset_root/'assets/paperdesk.ico'
    if os.name == 'nt' and icon.is_file():
        root.iconbitmap(default=str(icon))
    root.resizable(True,True)
    frame=ttk.Frame(root,padding=24)
    frame.pack(fill='both',expand=True)
    ttk.Label(frame,text='安装 PaperDesk',font=('Microsoft YaHei UI',18,'bold')).pack(anchor='w')
    ttk.Label(frame,text='选择安装目录。升级已有安装时会保留旧版本。').pack(anchor='w',pady=(8,16))
    path=tk.StringVar(value=DEFAULT_INSTALL_DIR)
    row=ttk.Frame(frame)
    row.pack(fill='x')
    entry=ttk.Entry(row,textvariable=path,width=60)
    def browse():
        selected=filedialog.askdirectory(parent=root,initialdir=str(Path(path.get()).parent),title='选择安装目录')
        if selected:
            path.set(selected)
    browse_button=ttk.Button(row,text='浏览…',command=browse)
    browse_button.pack(side='right',padx=(8,0))
    entry.pack(side='left',fill='x',expand=True)
    upgrade=tk.BooleanVar(value=False)
    upgrade_box=ttk.Checkbutton(frame,text='升级此目录中的已有 PaperDesk 安装',variable=upgrade)
    upgrade_box.pack(anchor='w',pady=(12,0))
    launch=tk.BooleanVar(value=True)
    shortcut=tk.BooleanVar(value=True)
    launch_box=ttk.Checkbutton(frame,text='安装完成后启动',variable=launch)
    launch_box.pack(anchor='w')
    shortcut_box=ttk.Checkbutton(frame,text='创建桌面快捷方式（保留已有快捷方式）',variable=shortcut)
    shortcut_box.pack(anchor='w')
    progress=ttk.Progressbar(frame,maximum=100)
    progress.pack(fill='x',pady=(14,4))
    status=tk.StringVar(value='首次安装请选择空目录。')
    status_row=ttk.Label(frame,textvariable=status,wraplength=610)
    status_row.pack(anchor='w')
    notice=tk.Frame(frame)
    badge=tk.Label(notice,font=('Microsoft YaHei UI',12,'bold'),padx=10)
    badge.pack(side='left',anchor='n',pady=8)
    notice_body=tk.Frame(notice)
    notice_body.pack(side='left',fill='both',expand=True,padx=(0,12),pady=8)
    heading=tk.Label(notice_body,font=('Microsoft YaHei UI',10,'bold'),anchor='w')
    heading.pack(fill='x')
    detail=tk.Label(notice_body,anchor='w',justify='left',wraplength=545)
    detail.pack(fill='x')
    def show_notice(title,description,success=False):
        background,accent=('#e5f2ee','#226551') if success else ('#fff2dc','#835311')
        for widget in (notice,badge,notice_body,heading,detail):
            widget.configure(background=background)
        badge.configure(text='✓' if success else '!',foreground=accent)
        heading.configure(text=title,foreground=accent)
        detail.configure(text=description,foreground='#24384a')
        status_row.pack_forget()
        notice.pack(fill='x',before=install_button,pady=(6,0))
        root.update_idletasks()
        root.minsize(width,max(height,root.winfo_reqheight()))
    messages=queue.Queue()
    state={'busy':False}
    controls=[entry,browse_button,upgrade_box,launch_box,shortcut_box]
    def begin():
        destination=path.get().strip()
        if not destination:
            show_notice('请选择安装目录','填写目录或选择「浏览」。')
            entry.focus_set()
            return
        notice.pack_forget()
        status_row.pack(anchor='w',before=install_button)
        status.set('正在准备安装…')
        state['busy']=True
        for control in controls+[install_button]:
            control.configure(state='disabled')
        options={'launch':launch.get(),'shortcut':shortcut.get()}
        install=upgrade_installation if upgrade.get() else install_baseline
        def worker():
            try:
                value=install(package,destination,**options,
                    progress=lambda n,text:messages.put(('progress',(n,text))))
                messages.put(('done',value))
            except Exception as error:
                messages.put(('error',str(error)))
        threading.Thread(target=worker,daemon=False).start()
    install_button=ttk.Button(frame,text='安装',command=begin)
    install_button.pack(anchor='e',pady=(8,0))
    def drain():
        try:
            while True:
                kind,value=messages.get_nowait()
                if kind=='progress':
                    progress['value']=value[0]
                    status.set(value[1])
                else:
                    state['busy']=False
                    if kind=='error':
                        for control in controls+[install_button]:
                            control.configure(state='normal')
                        show_notice('安装未完成',value)
                    else:
                        text=value['install_root']
                        if value['warnings']:
                            text+='\n\n'+'\n'.join(value['warnings'])
                        show_notice('安装完成',text,success=True)
                        install_button.configure(text='完成',state='normal',command=root.destroy)
                        install_button.focus_set()
                        return
        except queue.Empty:
            pass
        state['timer']=root.after(100,drain)
    root.protocol('WM_DELETE_WINDOW',lambda:None if state['busy'] else root.destroy())
    root.update_idletasks()
    width=max(660,root.winfo_reqwidth())
    height=max(360,root.winfo_reqheight())
    root.minsize(width,height)
    root.geometry(f'{width}x{height}')
    if diagnostic_report is not None:
        try:
            root.update_idletasks()
            _write_report(diagnostic_report,{'ok':True,'version':VERSION,'installed':False,'visible':False,
                'tcl_patchlevel':str(root.tk.call('info','patchlevel')),
                'tk_patchlevel':str(root.tk.call('set','tk_patchLevel')),
                'tk_scaling':float(root.tk.call('tk','scaling')),
                'screen_dpi':float(root.winfo_fpixels('1i')),
                'screen_size':[root.winfo_screenwidth(),root.winfo_screenheight()],
                'requested_size':[root.winfo_reqwidth(),root.winfo_reqheight()],
                'minimum_size':[width,height]})
        finally:
            root.destroy()
        return 0
    state['timer']=root.after(100,drain)
    try:
        root.mainloop()
    finally:
        try:
            root.after_cancel(state['timer'])
        except tk.TclError:
            pass
    return 0


def main(argv=None):
    parser=argparse.ArgumentParser(description='PaperDesk installer')
    parser.add_argument('--install-dir')
    parser.add_argument('--upgrade-existing',action='store_true',
                        help='Install a newer release into an existing PaperDesk directory')
    parser.add_argument('--no-launch',action='store_true')
    parser.add_argument('--no-shortcut',action='store_true')
    parser.add_argument('--report')
    parser.add_argument('--smoke-test',metavar='REPORT',help='Initialize hidden Tk UI and report runtime details without installing')
    args=parser.parse_args(argv)
    if args.upgrade_existing and not args.install_dir:
        parser.error('--upgrade-existing requires --install-dir')
    try:
        if args.smoke_test:
            return gui(diagnostic_report=args.smoke_test)
        package=bundled_package()
        if not args.install_dir:
            return gui(package)
        install=upgrade_installation if args.upgrade_existing else install_baseline
        result=install(package,args.install_dir,launch=not args.no_launch,shortcut=not args.no_shortcut)
        _write_report(args.report,result)
        return 0
    except Exception as error:
        try:
            _write_report(args.smoke_test or args.report,{'ok':False,'installed':False,'already_installed':isinstance(error,AlreadyInstalled),
                                       'error':str(error)})
        except OSError:
            pass
        if not args.install_dir and not args.smoke_test:
            if os.name=='nt':
                import ctypes
                ctypes.windll.user32.MessageBoxW(None,str(error),'PaperDesk 安装未完成',0x10)
            elif sys.stderr is not None:
                print(str(error),file=sys.stderr)
        elif sys.stderr is not None:
            print(str(error),file=sys.stderr)
        return 2 if isinstance(error,AlreadyInstalled) else 1


if __name__=='__main__':
    raise SystemExit(main())
