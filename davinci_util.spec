# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec (PyInstaller >= 6).
#   build:  uv run pyinstaller davinci_util.spec --noconfirm
#   launch: dist/DaVinciUtil/DaVinciUtil
#
# Note: ffmpeg / ffprobe / yt-dlp / subsai are NOT bundled (subsai ships its own
# venv + multi-GB whisper weights). They stay as system tools; the in-app Health
# panel reports any that are missing.

a = Analysis(
    ["run.py"],
    pathex=[],
    binaries=[],
    datas=[],
    hiddenimports=["watchdog.observers.inotify"],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="DaVinciUtil",
    console=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="DaVinciUtil")
