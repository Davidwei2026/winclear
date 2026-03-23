# build.spec — PyInstaller 打包配置
# 使用方法: pyinstaller build.spec
# 打包后运行: .\dist\SafeCleaner\SafeCleaner.exe

import os
from pathlib import Path

# SPECPATH 是 PyInstaller 提供的内置变量，直接使用
spec_root = Path(SPECPATH)

block_cipher = None

# 检查图标是否存在
icon_path = spec_root / 'assets' / 'icon.ico'
has_icon = icon_path.exists()
if not has_icon:
    print("Note: No icon.ico found, using default icon")

a = Analysis(
    ['main.py'],
    pathex=[str(spec_root)],
    binaries=[],
    datas=[
        # 包含 PowerShell 脚本
        ('ps', 'ps'),
    ],
    hiddenimports=[
        'tkinter',
        'tkinter.ttk',
        'tkinter.messagebox',
        'logging',
        'logging.handlers',
        'pathlib',
        'ctypes',
        'subprocess',
        'time',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'pytest',
        'test',
        'unittest',
        'idlelib',
        'lib2to3',
        'optparse',
        'distutils',
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

# 构建 EXE 参数
exe_kwargs = {
    'name': 'SafeCleaner',
    'debug': False,
    'bootloader_ignore_signals': False,
    'strip': False,
    'upx': True,
    'upx_exclude': [],
    'runtime_tmpdir': None,
    'console': False,
    'disable_windowed_traceback': False,
    'argv_emulation': False,
    'target_arch': None,
    'codesign_identity': None,
    'entitlements_file': None,
    'uac_admin': True,
    'uac_uiaccess': False,
    'winAllowElevation': True,
    'winMergeManifest': True,
    'winRequestedExecutionLevel': 'requireAdministrator',
}

# 只有图标存在时才添加
if has_icon:
    exe_kwargs['icon'] = str(icon_path)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    **exe_kwargs
)
