from __future__ import annotations

from PySide6.QtWidgets import QMessageBox

from core.catalog_check import collect_targets
from ui.catalog_check_dialog import CatalogCheckDialog
from ui.i18n import tr
from workers.catalog_verify_worker import CatalogVerifyWorker


class CatalogCheckMixin:
    def _on_check_catalog_all(self):
        targets = collect_targets()
        if not targets:
            QMessageBox.information(
                self, tr("catcheck.title"), tr("catcheck.catalog_empty"))
            return

        created = []

        def factory(rows, engine="", parent=None):
            worker = CatalogVerifyWorker(rows, engine)
            created.append(worker)
            return worker

        dialog = CatalogCheckDialog(
            targets,
            engine=getattr(self, "zpaq_bin", "") or "",
            parent=self,
            worker_factory=factory,
        )
        dialog.start()

        workers = getattr(self, "_workers", None)
        cleanup = getattr(self, "_cleanup_worker", None)
        if workers is not None and created and callable(cleanup):
            worker = created[0]
            workers.append(worker)
            worker.finished.connect(lambda w=worker: cleanup(w))

        dialog.exec()
        return dialog
