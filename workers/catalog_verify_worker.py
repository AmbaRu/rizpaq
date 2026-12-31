from __future__ import annotations

from PySide6.QtCore import QThread, Signal

from core.catalog_check import (
    STATE_FAIL,
    STATE_MISSING,
    STATE_OK,
    STATE_PENDING,
    is_warning,
    summarize,
    tail,
    verify_cmd,
)
from core.zpaq_cli import run_zpaq


class CatalogVerifyWorker(QThread):
    progress = Signal(dict)
    done = Signal(dict)

    def __init__(self, targets, engine, parent=None):
        super().__init__(parent)
        self._targets = [dict(item) for item in targets]
        self._engine = str(engine or "zpaqfranz")
        self._cancel = False
        self._proc = None

    def cancel_request(self):
        self._cancel = True
        self._kill()

    def _kill(self):
        proc = self._proc
        if proc is None:
            return
        for action in (proc.terminate, proc.kill):
            try:
                action()
            except Exception:
                pass

    def _remember_proc(self, proc):
        self._proc = proc
        if self._cancel:
            self._kill()

    def _execute(self, path: str) -> tuple:
        cmd = verify_cmd(self._engine, path)
        password = self._password(path)
        if password:
            cmd += ["-key", password]
        rc, text = run_zpaq(
            cmd,
            is_cancelled=lambda: self._cancel,
            set_proc=self._remember_proc,
        )
        self._proc = None
        return rc, text

    @staticmethod
    def _password(path: str):
        try:
            from core.password_store import get_password
            return get_password(str(path))
        except Exception:
            return None

    def _emit(self, index: int, row: dict) -> None:
        self.progress.emit({
            "index": index,
            "total": len(self._targets),
            "row": dict(row),
            "cancelled": self._cancel,
        })

    def run(self):
        results = []
        cancelled = False
        for index, item in enumerate(self._targets):
            if self._cancel:
                cancelled = True
                break
            row = dict(item)
            row["state"] = row.get("state") or STATE_PENDING
            if row["state"] == STATE_MISSING:
                results.append(row)
                self._emit(index, row)
                continue
            rc, text = self._execute(row["path"])
            row["rc"] = int(rc)
            # zpaqfranz 66.6+: rc=1 и «(with warnings)» — проверка прошла
            # с предупреждениями (старый архив без хешей и т. п.),
            # это не поломка архива.
            warning = is_warning(rc, text)
            row["state"] = (
                STATE_OK if (rc == 0 or warning) else STATE_FAIL
            )
            row["note"] = tail(text) if (rc != 0 and text) else ""
            if warning:
                row["warning"] = True
            results.append(row)
            self._emit(index, row)

        pending_rows = [dict(item) for item in self._targets[len(results):]]
        for row in pending_rows:
            row["state"] = STATE_PENDING
        self.done.emit({
            "total": len(self._targets),
            "done": len(results),
            "cancelled": cancelled or self._cancel,
            "results": results,
            "summary": summarize(results + pending_rows),
        })
