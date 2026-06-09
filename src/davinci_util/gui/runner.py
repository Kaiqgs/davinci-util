"""QProcess-based job runner: concurrency-limited execution with progress signals.

Bridges pure `Job` specs (commands layer) onto the Qt event loop. No business
logic — just process lifecycle, ffmpeg progress parsing and a concurrency cap.
QProcess is used instead of threads so subprocess I/O is event-driven and
cancellation is a clean `kill()`.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from PySide6.QtCore import QObject, QProcess, Signal

from ..commands import Job
from ..media import parse_progress_us


@dataclass
class _Running:
    job: Job
    proc: QProcess
    buf: str = ""          # stdout carry-over for partial lines
    last_frac: float = 0.0


class JobRunner(QObject):
    started = Signal(int)              # job id
    progress = Signal(int, float)     # job id, fraction 0..1
    log = Signal(int, str)            # job id, one line of output
    finished = Signal(int, bool, str)  # job id, ok, message

    def __init__(self, max_concurrent: int = 2, parent=None):
        super().__init__(parent)
        self._max = max(1, max_concurrent)
        self._queue: list[tuple[int, Job]] = []
        self._running: dict[int, _Running] = {}
        self._next_id = 0

    # --- public API ---

    def submit(self, job: Job) -> int:
        jid = self._next_id
        self._next_id += 1
        self._queue.append((jid, job))
        self._pump()
        return jid

    def cancel(self, jid: int) -> None:
        running = self._running.get(jid)
        if running is not None:
            running.proc.kill()
        else:
            self._queue = [(i, j) for i, j in self._queue if i != jid]

    def set_max_concurrent(self, n: int) -> None:
        self._max = max(1, n)
        self._pump()

    # --- scheduling ---

    def _pump(self) -> None:
        while self._queue and len(self._running) < self._max:
            jid, job = self._queue.pop(0)
            self._start(jid, job)

    def _start(self, jid: int, job: Job) -> None:
        proc = QProcess(self)
        proc.setProgram(job.argv[0])
        proc.setArguments(job.argv[1:])
        if job.cwd is not None:
            proc.setWorkingDirectory(str(job.cwd))
        proc.setProcessChannelMode(QProcess.SeparateChannels)
        proc.readyReadStandardOutput.connect(lambda i=jid: self._on_stdout(i))
        proc.readyReadStandardError.connect(lambda i=jid: self._on_stderr(i))
        proc.finished.connect(lambda code, _s, i=jid: self._on_finished(i, code))
        proc.errorOccurred.connect(lambda err, i=jid: self._on_error(i, err))
        self._running[jid] = _Running(job, proc)
        proc.start()
        self.started.emit(jid)

    # --- process I/O ---

    def _on_stdout(self, jid: int) -> None:
        running = self._running.get(jid)
        if running is None:
            return
        running.buf += bytes(running.proc.readAllStandardOutput()).decode("utf-8", "replace")
        *lines, running.buf = running.buf.split("\n")
        for line in lines:
            us = parse_progress_us(line)
            if us is not None:
                if running.job.duration_us:
                    running.last_frac = min(1.0, us / running.job.duration_us)
                    self.progress.emit(jid, running.last_frac)
            elif line.strip():
                self.log.emit(jid, line)

    def _on_stderr(self, jid: int) -> None:
        running = self._running.get(jid)
        if running is None:
            return
        text = bytes(running.proc.readAllStandardError()).decode("utf-8", "replace")
        for line in text.splitlines():
            if line.strip():
                self.log.emit(jid, line)

    def _on_finished(self, jid: int, code: int) -> None:
        if self._running.pop(jid, None) is None:
            return
        ok = code == 0
        self.finished.emit(jid, ok, "ok" if ok else f"exit code {code}")
        self._pump()

    def _on_error(self, jid: int, err) -> None:
        # FailedToStart etc. — finished() may never fire, so report here.
        if self._running.pop(jid, None) is None:
            return
        self.finished.emit(jid, False, f"process error ({err})")
        self._pump()
