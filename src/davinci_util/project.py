"""Project model: a folder holding in_video/ + out_video/, and proxy status scans.

The selected folder *is* the project; everything is computed relative to its root
(spec point 13). Scanning is pure and disk-only — runtime states like "proxying"
live in the GUI, not here.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from .media import is_video_file, proxy_name

IN_DIR = "in_video"
OUT_DIR = "out_video"


class ProxyState(str, Enum):
    MISSING = "missing"   # no proxy on disk yet
    SYNCED = "synced"     # proxy is at least as new as its source
    STALE = "stale"       # source changed after the proxy was built


@dataclass(frozen=True)
class ProxyItem:
    src: Path
    dst: Path
    state: ProxyState
    src_size: int


@dataclass(frozen=True)
class Project:
    root: Path

    @property
    def in_dir(self) -> Path:
        return self.root / IN_DIR

    @property
    def out_dir(self) -> Path:
        return self.root / OUT_DIR

    def ensure(self) -> None:
        """Create in_video/ and out_video/ if absent (spec point 4)."""
        self.in_dir.mkdir(parents=True, exist_ok=True)
        self.out_dir.mkdir(parents=True, exist_ok=True)

    def scan(self) -> list[ProxyItem]:
        """Every video source in in_video/, paired with its proxy status."""
        if not self.in_dir.is_dir():
            return []
        items: list[ProxyItem] = []
        for src in sorted(self.in_dir.iterdir()):
            if src.is_dir() or not is_video_file(src):
                continue
            dst = self.out_dir / proxy_name(src)
            items.append(ProxyItem(src, dst, _state(src, dst), _size(src)))
        return items


def _state(src: Path, dst: Path) -> ProxyState:
    if not dst.exists():
        return ProxyState.MISSING
    try:
        return ProxyState.SYNCED if dst.stat().st_mtime >= src.stat().st_mtime \
            else ProxyState.STALE
    except OSError:
        return ProxyState.MISSING


def _size(p: Path) -> int:
    try:
        return p.stat().st_size
    except OSError:
        return 0
