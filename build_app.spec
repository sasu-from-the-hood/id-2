# -*- mode: python ; coding: utf-8 -*-

block_cipher = None

import os
import shutil
import sys
from pathlib import Path

# Find Tesseract binary and data
tesseract_path = shutil.which('tesseract')
tesseract_binaries = []
tessdata_files = []

if tesseract_path:
    tesseract_binaries = [(tesseract_path, 'tesseract')]
    
    # Find tessdata directory
    possible_tessdata = [
        '/usr/share/tesseract-ocr/4.00/tessdata',
        '/usr/share/tesseract-ocr/5/tessdata',
        '/usr/share/tessdata',
    ]
    
    for tessdata_dir in possible_tessdata:
        if os.path.exists(tessdata_dir):
            # Include specific language files
            for lang_file in ['eng.traineddata', 'amh.traineddata', 'osd.traineddata']:
                lang_path = os.path.join(tessdata_dir, lang_file)
                if os.path.exists(lang_path):
                    tessdata_files.append((lang_path, 'tessdata'))
            break

# Find pyzbar shared libraries and dependencies
pyzbar_binaries = []
try:
    import pyzbar
    pyzbar_path = os.path.dirname(pyzbar.__file__)
    
    # Find the main shared library
    lib_names = ['libzbar.so', 'libzbar.so.0', 'zbar.so']
    main_lib = None
    
    for lib_name in lib_names:
        lib_path = os.path.join(pyzbar_path, lib_name)
        if os.path.exists(lib_path):
            main_lib = lib_path
            break
    
    if main_lib:
        # Add main library to root and pyzbar folder
        pyzbar_binaries.extend([
            (main_lib, '.'),
            (main_lib, 'pyzbar'),
        ])
        
        # Also look for any other shared libraries in pyzbar directory
        for file in os.listdir(pyzbar_path):
            if file.endswith('.so') or '.so.' in file:
                lib_full_path = os.path.join(pyzbar_path, file)
                pyzbar_binaries.extend([
                    (lib_full_path, '.'),
                    (lib_full_path, 'pyzbar'),
                ])
                
except ImportError:
    pass

# Find Noto fonts - use local font folder
font_files = []
local_font_dir = 'font'
if os.path.exists(local_font_dir):
    for font_name in ['NotoSans-Regular.ttf', 'NotoSans-Bold.ttf', 'NotoSansEthiopic-Regular.ttf', 'NotoSansEthiopic-Bold.ttf']:
        font_path = os.path.join(local_font_dir, font_name)
        if os.path.exists(font_path):
            font_files.append((font_path, 'font'))

# Fallback to system fonts
if not font_files:
    system_font_paths = [
        '/usr/share/fonts/truetype/noto',
        '/usr/share/fonts/noto',
        '/usr/local/share/fonts',
        os.path.expanduser('~/.fonts'),
    ]
    for font_dir in system_font_paths:
        if os.path.exists(font_dir):
            for font_name in ['NotoSans-Regular.ttf', 'NotoSans-Bold.ttf', 'NotoSansEthiopic-Regular.ttf', 'NotoSansEthiopic-Bold.ttf']:
                for root, dirs, files in os.walk(font_dir):
                    if font_name in files:
                        font_path = os.path.join(root, font_name)
                        font_files.append((font_path, 'font'))
                        break

a = Analysis(
    ['web_server.py', 'setup_runtime.py'],
    pathex=[],
    binaries=tesseract_binaries + pyzbar_binaries,
    datas=[
        ('data', 'data'),
        ('font', 'font'),
        ('setup_runtime.py', '.'),
    ] + tessdata_files + font_files,
    hiddenimports=[
        'PIL._tkinter_finder',
        'tkinter',
        'tkinter.ttk',
        'flask',
        'werkzeug',
        'jinja2',
        'click',
        'itsdangerous',
        'markupsafe',
        'qrcode',
        'barcode',
        'cv2',
        'numpy',
        'fitz',
        'pytesseract',
        'pyzbar',
        'pyzbar.pyzbar',
        'pyzbar.wrapper',
        'pyzbar.zbar_library',
        'convertdate',
        'pkg_resources.py2_warn',
    ],
    hookspath=['.'],
    hooksconfig={},
    runtime_hooks=['setup_runtime.py'],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='EthiopianIDGenerator',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,  # Show console for testing
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,  # Add icon path if you have one
)
