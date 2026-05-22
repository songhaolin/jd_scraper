# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import (
    collect_all,
    collect_data_files,
    collect_dynamic_libs,
    collect_submodules,
)


def safe_collect_all(package):
    try:
        return collect_all(package)
    except Exception:
        return [], [], []


datas = [('src', 'src')]
binaries = []
hiddenimports = []

for package in (
    'paddleocr',
    'paddle',
    'shapely',
    'skimage',
    'lmdb',
    'pyclipper',
    'rapidfuzz',
    'albumentations',
    'albucore',
):
    package_datas, package_binaries, package_hiddenimports = safe_collect_all(package)
    datas += package_datas
    binaries += package_binaries
    hiddenimports += package_hiddenimports

binaries += collect_dynamic_libs('paddle')

for package in ('Cython', 'paddleocr', 'shapely'):
    datas += collect_data_files(package, include_py_files=True)

for package in ('paddleocr', 'ppocr', 'tools', 'ppstructure', 'shapely'):
    hiddenimports += collect_submodules(package)

hiddenimports = sorted(set(hiddenimports))


a = Analysis(
    ['ocr_smoke.py'],
    pathex=['.'],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=['pyi_rth_paddle_libs.py'],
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
    name='ocr_smoke',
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
    name='ocr_smoke',
)

