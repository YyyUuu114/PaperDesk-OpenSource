"""Small stable Windows entry point; no Qt or PDF dependencies."""
from __future__ import annotations
import ctypes
import json
import os
from pathlib import Path
import subprocess
import sys

from update_core import _selected_install, UpdateError
from component_integrity import ComponentIntegrity


def _message(text):
    if os.name == 'nt':
        ctypes.windll.user32.MessageBoxW(None,str(text),'PaperDesk 启动未完成',0x10)
    elif sys.stderr is not None:
        print(text,file=sys.stderr)


def _checked_install(install_root):
    current = _selected_install(install_root)
    if current is not None:
        root = Path(current['install_root']) / current['directory']
        result = ComponentIntegrity(root, current['version']).check('core')
        if not result.ok:
            raise UpdateError(result.message())
    return current


def launch(install_root, arguments=()):
    """Check startup components and forward argv to the selected version."""
    current = _checked_install(install_root)
    if current is None:
        raise UpdateError('未找到 PaperDesk 基线安装，请使用安装器完成首次安装。')
    environment = dict(os.environ, PAPERDESK_INSTALL_ROOT=current['install_root'],
                       PYINSTALLER_RESET_ENVIRONMENT='1')
    # A frozen launcher must not make its temporary Python DLL directory win
    # over the separately bundled application's DLLs.
    if os.name == 'nt' and getattr(sys,'frozen',False):
        ctypes.windll.kernel32.SetDllDirectoryW(None)
    try:
        subprocess.Popen([current['executable'],*map(str,arguments)],
                         cwd=str(Path(current['executable']).parent),env=environment,
                         creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
    except OSError:
        raise UpdateError('无法启动当前 PaperDesk 版本，请检查安装文件是否完整或被安全软件拦截。') from None
    return current


def main(argv=None, install_root=None):
    arguments=list(sys.argv[1:] if argv is None else argv)
    root = (Path(install_root) if install_root is not None else
            Path(sys.executable if getattr(sys,'frozen',False) else __file__).absolute().parent)
    report = None
    if arguments and arguments[0]=='--diagnose':
        if len(arguments)!=2:
            _message('诊断用法：PaperDesk.exe --diagnose REPORT_PATH')
            return 2
        report=Path(arguments[1])
    try:
        if report is None:
            launch(root,arguments)
        else:
            current=_checked_install(root)
            if current is None:
                raise UpdateError('未找到已安装的 PaperDesk 版本。')
            report.parent.mkdir(parents=True,exist_ok=True)
            report.write_text(json.dumps({'ok':True,'version':current['version'],
                'install_root':current['install_root'],'target':current['executable'],
                'previous':current['previous'],'launched':False},ensure_ascii=False,indent=2),encoding='utf-8')
        return 0
    except (UpdateError,OSError) as error:
        if report is not None:
            try:
                report.parent.mkdir(parents=True,exist_ok=True)
                report.write_text(json.dumps({'ok':False,'error':str(error),'launched':False},
                    ensure_ascii=False,indent=2),encoding='utf-8')
            except OSError:
                pass
        else:
            _message(error)
        return 1


if __name__=='__main__':
    raise SystemExit(main())
