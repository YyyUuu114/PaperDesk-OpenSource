from pathlib import Path
import re
import runpy
from PyInstaller.utils.win32.versioninfo import VSVersionInfo, FixedFileInfo, StringFileInfo, StringTable, StringStruct, VarFileInfo, VarStruct

root=Path(SPECPATH)
version=(root/'VERSION').read_text(encoding='utf-8').strip()
if not re.fullmatch(r'(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)',version):
    raise ValueError('Invalid release VERSION')
number=tuple(map(int,version.split('.')))+(0,)
resource=VSVersionInfo(ffi=FixedFileInfo(filevers=number,prodvers=number,mask=0x3f,
    flags=0,OS=0x40004,fileType=1,subtype=0,date=(0,0)),kids=[StringFileInfo([StringTable('040904B0',[
    StringStruct('FileDescription','PaperDesk Stable Launcher'),StringStruct('FileVersion',version),
    StringStruct('ProductVersion',version),StringStruct('ProductName','PaperDesk'),
    StringStruct('OriginalFilename','PaperDesk.exe')])]),VarFileInfo([VarStruct('Translation',[1033,1200])])])
a=Analysis([str(root/'source/bootstrap.py')],pathex=[str(root/'source')],
    binaries=[],datas=[],hiddenimports=[],hookspath=[],hooksconfig={},runtime_hooks=[],
    excludes=['PySide6','pymupdf','fitz','torch','transformers','tkinter'],noarchive=False,optimize=0)
a.binaries=runpy.run_path(str(root/'build_policy.py'))['filter_binaries'](a.binaries)
pyz=PYZ(a.pure)
exe=EXE(pyz,a.scripts,a.binaries,a.datas,[],name='PaperDesk',debug=False,
    bootloader_ignore_signals=False,strip=False,upx=False,console=False,
    disable_windowed_traceback=True,version=resource,uac_admin=False,icon=str(root/'assets/paperdesk.ico'))
