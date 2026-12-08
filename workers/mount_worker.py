                       

from __future__ import annotations

from pathlib import Path
from typing import List

from PySide6.QtCore import QThread, Signal

from core import mount as M


class MountWorker(QThread):
    pass











    # FILETIME — 64-битное число; Qt int обрезал бы его до 32 бит.
    mounted = Signal(int, object)
    output = Signal(str)
    failed = Signal(str)

    def __init__(self, cmd: List[str], detached: bool = False,
                 test_only: bool = False, parent=None):
        super().__init__(parent)
        self.cmd = list(cmd)
        self.detached = bool(detached)
        self.test_only = bool(test_only)
        self.pid = 0
        self.created = 0
        self.proc = None
        self.log_path = M.mount_log_path()

    def run(self):
        try:
            self.proc = M.start_mount(
                self.cmd, detached=self.detached,
                log_path=self.log_path,
            )
            self.pid = int(self.proc.pid or 0)
            self.created = M.process_created(self.pid)
        except Exception as exc:
            self.failed.emit(str(exc))
            return

        if self.test_only:
            try:
                self.proc.wait(timeout=600)
            except Exception as exc:
                self.failed.emit(str(exc))
                return
            try:
                text = Path(self.log_path).read_text(
                    encoding="utf-8", errors="replace"
                )
            except OSError:
                text = ""
            self.output.emit(text)
            return

        ok, tail = M.wait_mount_started(self.proc, self.log_path)
        if ok:
            self.mounted.emit(self.pid, self.created)
        else:
            self.failed.emit(tail or "zpaqfranz mount exited immediately")
