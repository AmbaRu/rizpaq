from __future__ import annotations

import time
from pathlib import Path

from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from core.catalog_check import STATE_FAIL, STATE_MISSING, STATE_OK, STATE_PENDING
from core.report_html import render_catalog_check_html
from ui import i18n, skins
from ui.i18n import tr
from ui.presentation import format_size
from workers.catalog_verify_worker import CatalogVerifyWorker

COL_PATH = 0
COL_SIZE = 1
COL_BACKUP = 2
COL_PAR2 = 3
COL_CHECK = 4
COLUMN_COUNT = 5

_STATE_COLOR = {
    STATE_OK: "OK_GREEN",
    STATE_FAIL: "DIFF_REMOVED",
    STATE_MISSING: "DIFF_REMOVED",
    STATE_PENDING: "TEXT_MUTED",
}


def _label(group: str, key) -> str:
    return tr(f"catcheck.{group}.{key}")


class CatalogCheckDialog(QDialog):
    def __init__(self, targets, engine: str = "", parent=None,
                 worker_factory=None):
        super().__init__(parent)
        self.setWindowTitle(tr("catcheck.title"))
        self.resize(1080, 600)

        self._engine = str(engine or "")
        self._rows = [dict(row) for row in (targets or [])]
        self._factory = worker_factory or CatalogVerifyWorker
        self._worker = None
        self._started = False
        self._summary = {}

        self._build()
        self._fill()

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        self.hint_label = QLabel(tr("catcheck.hint"))
        self.hint_label.setWordWrap(True)
        layout.addWidget(self.hint_label)

        self.empty_label = QLabel(tr("catcheck.empty"))
        self.empty_label.setWordWrap(True)
        self.empty_label.setVisible(not self._rows)
        layout.addWidget(self.empty_label)

        self.table = QTableWidget()
        self.table.setColumnCount(COLUMN_COUNT)
        self.table.setHorizontalHeaderLabels([
            tr("catcheck.col.archive"),
            tr("catcheck.col.size"),
            tr("catcheck.col.backup"),
            tr("catcheck.col.par2"),
            tr("catcheck.col.check"),
        ])
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.verticalHeader().setVisible(False)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(COL_PATH, QHeaderView.Stretch)
        for column in (COL_SIZE, COL_BACKUP, COL_PAR2, COL_CHECK):
            header.setSectionResizeMode(column, QHeaderView.ResizeToContents)
        layout.addWidget(self.table, 1)

        self.progress = QProgressBar()
        self.progress.setRange(0, max(len(self._rows), 1))
        self.progress.setValue(0)
        layout.addWidget(self.progress)

        self.progress_label = QLabel("")
        layout.addWidget(self.progress_label)

        self.summary_label = QLabel("")
        self.summary_label.setWordWrap(True)
        layout.addWidget(self.summary_label)

        buttons = QHBoxLayout()
        self.stop_btn = QPushButton(tr("catcheck.btn.stop"))
        self.stop_btn.clicked.connect(self._on_stop)
        self.stop_btn.setEnabled(bool(self._rows))
        self.export_btn = QPushButton(tr("catcheck.btn.export"))
        self.export_btn.setEnabled(False)
        self.export_btn.clicked.connect(self._on_export)
        self.close_btn = QPushButton(tr("catcheck.btn.close"))
        self.close_btn.clicked.connect(self.reject)
        buttons.addWidget(self.stop_btn)
        buttons.addStretch(1)
        buttons.addWidget(self.export_btn)
        buttons.addWidget(self.close_btn)
        layout.addLayout(buttons)

    def _fill(self) -> None:
        self.table.setRowCount(len(self._rows))
        for index in range(len(self._rows)):
            for column in range(COLUMN_COUNT):
                self.table.setItem(index, column, QTableWidgetItem(""))
            self._render(index)

    def _render(self, index: int) -> None:
        row = self._rows[index]
        state = str(row.get("state") or STATE_PENDING)
        self._set(index, COL_PATH, row.get("path", ""))
        path_item = self.table.item(index, COL_PATH)
        if path_item is not None:
            path_item.setToolTip(str(row.get("path") or ""))
        self._set(index, COL_SIZE, format_size(int(row.get("size") or 0)))
        self._set(index, COL_BACKUP,
                  _label("backup", row.get("backup") or "unknown"))
        self._set(index, COL_PAR2, _label("par2", row.get("par2") or "none"))
        item = self.table.item(index, COL_CHECK)
        if item is None:
            item = QTableWidgetItem("")
            self.table.setItem(index, COL_CHECK, item)
        item.setText(_label("state", state))
        token = _STATE_COLOR.get(state)
        if token:
            item.setForeground(QBrush(QColor(skins.color(token))))
        item.setToolTip(str(row.get("note") or ""))

    def _set(self, index: int, column: int, text) -> None:
        item = self.table.item(index, column)
        if item is None:
            item = QTableWidgetItem("")
            self.table.setItem(index, column, item)
        item.setText(str(text))

    def start(self) -> None:
        if self._started or not self._rows:
            return
        self._started = True
        self._worker = self._factory(self._rows, self._engine)
        self._worker.progress.connect(self._on_progress)
        self._worker.done.connect(self._on_done)
        self._worker.start()
        self.progress_label.setText(
            tr("catcheck.progress", done=0, total=len(self._rows)))

    def _on_progress(self, payload: dict) -> None:
        index = int(payload.get("index") or 0)
        if 0 <= index < len(self._rows):
            self._rows[index] = dict(payload.get("row") or {})
            self._render(index)
        total = int(payload.get("total") or len(self._rows))
        self.progress.setValue(min(index + 1, total))
        self.progress_label.setText(
            tr("catcheck.progress", done=index + 1, total=total))

    def _on_done(self, payload: dict) -> None:
        summary = dict(payload.get("summary") or {})
        self._summary = summary
        total = int(payload.get("total") or len(self._rows))
        done = int(payload.get("done") or 0)
        cancelled = bool(payload.get("cancelled"))
        self.progress.setValue(done if cancelled else total)
        self.progress_label.setText(
            tr("catcheck.progress", done=done if cancelled else total,
               total=total))

        if cancelled:
            text = tr("catcheck.summary.stopped", done=done, total=total)
            color = skins.color("WARN_ORANGE")
        else:
            bad = int(summary.get("failed") or 0) + int(summary.get("missing") or 0)
            if bad:
                text = tr("catcheck.summary.fail", failed=bad, total=total)
                color = skins.color("DIFF_REMOVED")
            else:
                text = tr("catcheck.summary.ok", total=total)
                color = skins.color("OK_GREEN")
        self.summary_label.setText(text)
        self.summary_label.setStyleSheet(f"color: {color};")
        self.export_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)

    def _on_stop(self) -> None:
        worker = self._worker
        if worker is not None:
            try:
                worker.cancel_request()
            except Exception:
                pass
        self.stop_btn.setEnabled(False)

    def _on_export(self) -> None:
        suggested = time.strftime(
            "rizpaq-catalog-check-%Y%m%d-%H%M.html")
        path, _ = QFileDialog.getSaveFileName(
            self,
            tr("catcheck.export.title"),
            suggested,
            tr("catcheck.export.filter"),
        )
        if not path:
            return
        try:
            Path(path).write_text(
                render_catalog_check_html(self._payload()), encoding="utf-8")
        except OSError as exc:
            QMessageBox.warning(
                self, tr("catcheck.title"),
                tr("catcheck.export.failed", error=str(exc)))
            return
        self.summary_label.setText(
            tr("catcheck.export.done", path=str(path)))

    def _payload(self) -> dict:
        rows = []
        for row in self._rows:
            state = str(row.get("state") or STATE_PENDING)
            rows.append({
                "path": row.get("path", ""),
                "size": int(row.get("size") or 0),
                "backup": _label("backup", row.get("backup") or "unknown"),
                "par2": _label("par2", row.get("par2") or "none"),
                "check": _label("state", state),
                "state": state,
                "note": row.get("note", ""),
            })
        return {
            "title": tr("catcheck.title"),
            "lang": i18n.current_language(),
            "generated": time.strftime("%d.%m.%Y %H:%M"),
            "summary_text": self.summary_label.text(),
            "labels": {
                "archive": tr("catcheck.col.archive"),
                "size": tr("catcheck.col.size"),
                "backup": tr("catcheck.col.backup"),
                "par2": tr("catcheck.col.par2"),
                "check": tr("catcheck.col.check"),
                "note": tr("catcheck.col.note"),
            },
            "rows": rows,
        }

    def closeEvent(self, event) -> None:
        worker = self._worker
        if worker is not None:
            if not self._started_done(worker):
                try:
                    worker.cancel_request()
                except Exception:
                    pass
            try:
                worker.wait(5000)
            except Exception:
                pass
        super().closeEvent(event)

    @staticmethod
    def _started_done(worker) -> bool:
        try:
            return not worker.isRunning()
        except Exception:
            return True
