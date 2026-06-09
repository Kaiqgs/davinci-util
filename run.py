#!/usr/bin/env python3
"""Direct-launch / PyInstaller entry point.

Kept at repo root so PyInstaller has a plain script to analyse:
    uv run pyinstaller davinci_util.spec --noconfirm
"""
from davinci_util.gui.app import main

if __name__ == "__main__":
    raise SystemExit(main())
