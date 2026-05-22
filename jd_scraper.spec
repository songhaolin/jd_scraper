# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller package config.
Run: pyinstaller jd_scraper.spec --clean --noconfirm
"""

from pathlib import Path

from PyInstaller.utils.hooks import (
    collect_all,
    collect_data_files,
    collect_dynamic_libs,
    collect_submodules,
)


block_cipher = None


def safe_collect_all(package):
    try:
        return collect_all(package)
    except Exception:
        return [], [], []


datas = [('src', 'src'), ('tools', 'tools')]
binaries = []
hiddenimports = [
    'playwright',
    'playwright.async_api',
    'playwright.sync_api',
    'paddleocr',
    'paddle',
    'Cython',
    'pytesseract',
    'openpyxl',
    'openpyxl.styles',
    'pandas',
    'xlrd',
    'PIL',
    'PIL.Image',
    'httpx',
    'httpcore',
    'h2',
    'h11',
    'asyncio',
    're',
    'json',
    'logging',
    'tkinter',
    'tkinter.ttk',
    'tkinter.filedialog',
    'tkinter.messagebox',
    'tkinter.scrolledtext',
]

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

for package in ('Cython', 'paddleocr'):
    datas += collect_data_files(package, include_py_files=True)

for package in ('paddleocr', 'ppocr', 'tools', 'ppstructure'):
    hiddenimports += collect_submodules(package)

hiddenimports = sorted(set(hiddenimports))

ocr_model_root = Path.home() / '.paddleocr' / 'whl'
for relative_path in (
    Path('cls') / 'ch_ppocr_mobile_v2.0_cls_infer',
    Path('det') / 'ch' / 'ch_PP-OCRv4_det_infer',
    Path('rec') / 'ch' / 'ch_PP-OCRv4_rec_infer',
):
    model_dir = ocr_model_root / relative_path
    if model_dir.exists():
        datas.append((str(model_dir), str(Path('ocr_models') / relative_path)))


a = Analysis(
    ['gui.py'],
    pathex=['.'],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=['pyi_rth_paddle_libs.py'],
    excludes=[
        'matplotlib',
        'tensorflow',
        'torch',
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='product_detail_image_ocr_tool',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='product_detail_image_ocr_tool',
)
