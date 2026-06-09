"""watchdog -> Qt bridge: fire `changed` when in_video/ or out_video/ change.

Keeps the proxy panel honest when clips are dropped in or proxies appear/vanish
outside the app (spec point 9). watchdog runs its own thread; events are marshalled
to the GUI thread via a queued signal, then debounced so a burst collapses into one
refresh.
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Signal
from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer


class _Emitter(FileSystemEventHandler):
    def __init__(self, poke):
        super().__init__()
        self._poke = poke

    def on_any_event(self, event):
        self._poke()


class ProjectWatcher(QObject):
    changed = Signal()
    _poked = Signal()  # internal: crosses watchdog thread -> GUI thread

    def __init__(self, parent=None):
        super().__init__(parent)
        self._obs: Observer | None = None
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(300)
        self._timer.timeout.connect(self.changed)
        # queued because it is emitted from the watchdog thread
        self._poked.connect(self._timer.start)

    def watch(self, *dirs: Path) -> None:
        self.stop()
        obs = Observer()
        handler = _Emitter(self._poked.emit)
        for d in dirs:
            if d.is_dir():
                obs.schedule(handler, str(d), recursive=False)
        obs.start()
        self._obs = obs

    def stop(self) -> None:
        if self._obs is not None:
            self._obs.stop()
            self._obs.join(timeout=2)
            self._obs = None
