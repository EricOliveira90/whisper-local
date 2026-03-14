# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller spec file for Whisper Local.

Build: pyinstaller whisper_local.spec
Output: dist/WhisperLocal/WhisperLocal.exe
"""

import os
import sys
from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs

block_cipher = None

# Collect data files from packages that need them
sounddevice_data = collect_data_files('sounddevice')
faster_whisper_data = collect_data_files('faster_whisper')
ctranslate2_data = collect_data_files('ctranslate2')
ctranslate2_libs = collect_dynamic_libs('ctranslate2')

# Plyer notification backend data
plyer_data = collect_data_files('plyer')

a = Analysis(
    ['tray_app.py'],
    pathex=[],
    binaries=ctranslate2_libs,
    datas=[
        ('config.py', '.'),
        ('startup.py', '.'),
        ('icon.ico', '.'),
    ] + sounddevice_data + faster_whisper_data + ctranslate2_data + plyer_data,
    hiddenimports=[
        'faster_whisper',
        'ctranslate2',
        'sounddevice',
        'keyboard',
        'pystray',
        'pystray._win32',
        'PIL',
        'PIL.Image',
        'PIL.ImageDraw',
        'plyer',
        'plyer.platforms.win',
        'plyer.platforms.win.notification',
        'pyperclip',
        'numpy',
        'huggingface_hub',
        'tokenizers',
        'av',
        'winreg',
        'json',
        'queue',
        'threading',
        'gc',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'tkinter',
        'matplotlib',
        'scipy',
        'pandas',
        'pytest',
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
    name='WhisperLocal',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,  # No console window (tray app)
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='icon.ico',
    uac_admin=False,  # No admin required
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='WhisperLocal',
)
