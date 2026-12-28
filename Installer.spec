from pathlib import Path
import json
import os
import re
import runpy
from zipfile import ZipFile
from PyInstaller.utils.win32.versioninfo import VSVersionInfo, FixedFileInfo, StringFileInfo, StringTable, StringStruct, VarFileInfo, VarStruct

root=Path(SPECPATH)
version=(root/'VERSION').read_text(encoding='utf-8').strip()
if not re.fullmatch(r'(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)',version):
    raise ValueError('Invalid release VERSION')
payload=Path(os.environ.get('PAPERDESK_INSTALL_PACKAGE','')).absolute()
if not payload.is_file():
    raise ValueError('Set PAPERDESK_INSTALL_PACKAGE to the versioned portable ZIP before building Installer.spec')
archive_root=f'PaperDesk-{version}-windows-x64-portable'
with ZipFile(payload) as archive:
    manifest=json.loads(archive.read(archive_root+'/release-manifest.json'))
    if manifest.get('version')!=version or manifest.get('update_schema')!=1:
        raise ValueError('Installer VERSION and portable update manifest do not match')
    archive.getinfo(archive_root+'/bootstrap/PaperDesk.exe')
number=tuple(map(int,version.split('.')))+(0,)
resource=VSVersionInfo(ffi=FixedFileInfo(filevers=number,prodvers=number,mask=0x3f,
    flags=0,OS=0x40004,fileType=1,subtype=0,date=(0,0)),kids=[StringFileInfo([StringTable('040904B0',[
    StringStruct('FileDescription','PaperDesk Baseline Installer'),StringStruct('FileVersion',version),
    StringStruct('ProductVersion',version),StringStruct('ProductName','PaperDesk'),
    StringStruct('OriginalFilename',f'PaperDesk-{version}-Setup.exe')])]),VarFileInfo([VarStruct('Translation',[1033,1200])])])
a=Analysis([str(root/'source/setup_installer.py')],pathex=[str(root/'source')],
    binaries=[],datas=[(str(root/'assets/paperdesk.ico'),'assets'), (str(root/'VERSION'),'.')],hiddenimports=[],hookspath=[],hooksconfig={},runtime_hooks=[],
    excludes=['PySide6','pymupdf','fitz','torch','transformers'],noarchive=False,optimize=0)
# Explicit destination name: the original portable ZIP filename is versioned.
a.datas += [('payload.zip',str(payload),'DATA')]
a.binaries=runpy.run_path(str(root/'build_policy.py'))['filter_binaries'](a.binaries)
pyz=PYZ(a.pure)
exe=EXE(pyz,a.scripts,a.binaries,a.datas,[],name=f'PaperDesk-{version}-Setup',debug=False,
    bootloader_ignore_signals=False,strip=False,upx=False,console=False,
    disable_windowed_traceback=True,version=resource,uac_admin=False,icon=str(root/'assets/paperdesk.ico'))
