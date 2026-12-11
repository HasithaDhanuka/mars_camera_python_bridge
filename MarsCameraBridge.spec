# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['mars_camera_bridge.py'],
    pathex=['C:/Program Files/iCentral/iCentral/Development/Samples/Python/IMV/MVSDK'],
    binaries=[],
    datas=[],
    hiddenimports=['IMVApi', 'IMVDefines'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='MarsCameraBridge',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='MarsCameraBridge',
)
