# -*- mode: python ; coding: utf-8 -*-
a = Analysis(['run.py'],pathex=[],binaries=[],datas=[('browser_extension','browser_extension')],hiddenimports=[],hookspath=[],hooksconfig={},runtime_hooks=[],excludes=['PySide6.QtWebEngineCore','PySide6.QtWebEngineWidgets'],noarchive=False)
host_a = Analysis(['browser_host_entry.py'],pathex=[],binaries=[],datas=[],hiddenimports=[],hookspath=[],hooksconfig={},runtime_hooks=[],excludes=['PySide6'],noarchive=False)
pyz = PYZ(a.pure)
host_pyz = PYZ(host_a.pure)
exe = EXE(pyz,a.scripts,[],exclude_binaries=True,name='DeskMate',debug=False,bootloader_ignore_signals=False,strip=False,upx=True,console=False,disable_windowed_traceback=False)
host_exe = EXE(host_pyz,host_a.scripts,[],exclude_binaries=True,name='DeskMateBrowserHost',debug=False,bootloader_ignore_signals=False,strip=False,upx=True,console=True,disable_windowed_traceback=False)
coll = COLLECT(exe,host_exe,a.binaries,a.datas,host_a.binaries,host_a.datas,strip=False,upx=True,upx_exclude=[],name='DeskMate')
