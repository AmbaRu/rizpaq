                       

from __future__ import annotations

from PySide6.QtCore import QThread, Signal

from core import mount as M


class WinFspDownloadWorker(QThread):
    pass






    done = Signal(str)
    failed = Signal(str)

    def run(self):
        try:
            path = M.download_winfsp(M.winfsp_cache_dir())
        except Exception as exc:
            self.failed.emit(str(exc))
            return
        self.done.emit(str(path))
