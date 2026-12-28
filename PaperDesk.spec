from pathlib import Path
import re
import runpy
from PyInstaller.utils.win32.versioninfo import VSVersionInfo, FixedFileInfo, StringFileInfo, StringTable, StringStruct, VarFileInfo, VarStruct
from PyInstaller.utils.hooks import collect_data_files
root = Path(SPECPATH)
version = (root/'VERSION').read_text(encoding='utf-8').strip()
if not re.fullmatch(r'(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)', version):
    raise ValueError('Invalid release VERSION')
version_tuple = tuple(map(int, version.split('.'))) + (0,)
version_resource = VSVersionInfo(
    ffi=FixedFileInfo(filevers=version_tuple, prodvers=version_tuple, mask=0x3f,
                     flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0, date=(0,0)),
    kids=[StringFileInfo([StringTable('040904B0',[
        StringStruct('FileDescription','PaperDesk PDF Editor'),
        StringStruct('FileVersion',version), StringStruct('ProductVersion',version),
        StringStruct('ProductName','PaperDesk'), StringStruct('InternalName','PaperDesk'),
        StringStruct('OriginalFilename','PaperDesk.exe'),
    ])]), VarFileInfo([VarStruct('Translation',[1033,1200])])])
a = Analysis([str(root/'source/launcher.py')],
    pathex=[str(root/'source')],
    binaries=[], datas=[(str(root/'source/ocr_windows.ps1'),'.'),(str(root/'VERSION'),'.'),(str(root/'ocr-runtime/runner.py'),'ocr_runtime')]
        + [(str(path),'assets') for path in sorted((root/'assets').glob('paperdesk*')) if path.suffix in {'.png','.ico'}]
        + [(str(path),'assets/formula') for path in sorted((root/'assets/formula').iterdir()) if path.is_file()]
        + [(str(root/'assets/scrollbars'/name),'assets/scrollbars') for name in ('up.png','down.png','left.png','right.png')]
        + collect_data_files('ziamath') + collect_data_files('ziafont') + collect_data_files('latex2mathml'),
    hiddenimports=[], hookspath=[str(root/'source/build_hooks')], hooksconfig={}, runtime_hooks=[],
    excludes=[], noarchive=False, optimize=0)
# Qt 6.12 uses Windows' ICU API (unversioned exports). PATH can contain a
# different ICU build whose exports end in _78. Never bundle that system-DLL
# namesake: Windows 10/11 supplies the matching ICU forwarding library.
a.binaries = runpy.run_path(str(root/'build_policy.py'))['filter_binaries'](a.binaries)
pyz = PYZ(a.pure)
exe = EXE(pyz,a.scripts,[],exclude_binaries=True,name='PaperDesk',debug=False,
    bootloader_ignore_signals=False,strip=False,upx=False,console=False,
    disable_windowed_traceback=False,version=version_resource,icon=str(root/'assets/paperdesk.ico'))
coll = COLLECT(exe,a.binaries,a.datas,strip=False,upx=False,name='PaperDesk')
