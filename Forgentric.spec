# -*- mode: python ; coding: utf-8 -*-
# PyInstaller single-file desktop package. Build on the target operating system.
a = Analysis(
    ["desktop.py"],
    pathex=[],
    binaries=[],
    datas=[("templates", "templates"), ("static", "static"), ("schema.sql", ".")],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, a.binaries, a.datas,
    [], name="Forgentric", debug=False,
    bootloader_ignore_signals=False,
    strip=False, upx=False, console=True,
)
