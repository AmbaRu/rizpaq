from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QDialog, QMessageBox

from core import disk_image, sftp_ops, surface_ops
from ui.i18n import tr
from ui.tool_dialogs import DiskImageDialog, SftpDialog, SurfaceDialog


class ToolActionsMixin:
    """Образы дисков, загрузка на SFTP и тест поверхности."""

    def _tool_zpaq(self) -> str:
        return str(getattr(self, "zpaq_bin", "") or "zpaqfranz")

    def _tool_current_archive(self) -> str:
        arc = str(getattr(self, "archive_path", "") or "")
        return arc if arc.lower().endswith(".zpaq") else ""

    def _tool_ready(self) -> bool:
        if getattr(self, "zpaq_available", True) is False:
            QMessageBox.warning(
                self, tr("tool.error_title"), tr("zpaq.not_found_text")
            )
            return False
        return True

    def _run_tool_steps(self, steps: list, title: str) -> None:
        if not steps:
            return
        from ui.operation_progress_dialog import OperationProgressDialog
        from workers.zpaq_worker import ZpaqWorker

        dlg = OperationProgressDialog(title, self)
        dlg._auto_close_on_ok = False
        self._tool_progress_dialog = dlg

        def start(index: int) -> None:
            step = steps[index]
            status = step.get("status") or tr("tool.running")
            if index == 0:
                dlg.begin(step.get("title") or title, status)
            else:
                dlg.next_stage(step.get("title") or title, status)

            cmd = list(step["cmd"])
            log_command = getattr(self, "log_command", None)
            if callable(log_command):
                try:
                    log_command(cmd, step.get("password"))
                except Exception:
                    pass

            worker = ZpaqWorker("tool", cmd, {"step": index}, parent=self)
            self._tool_worker = worker
            dlg.cancelRequested.connect(worker.cancel_request)
            worker.line_received.connect(dlg.append_output)
            worker.percent.connect(dlg.set_percent)

            workers = getattr(self, "_workers", None)
            cleanup = getattr(self, "_cleanup_worker", None)
            if callable(cleanup):
                worker.finished.connect(lambda w=worker: cleanup(w))
            if workers is not None:
                workers.append(worker)

            def done(res, index=index):
                rc = int(res.get("rc") or 0)
                if res.get("cancelled"):
                    dlg.finish(False, tr("tool.cancelled"))
                    return
                if rc not in (0, 1):
                    dlg.finish(False, tr("tool.failed").format(rc=rc))
                    return
                if index + 1 < len(steps):
                    start(index + 1)
                    return
                dlg.finish(True, tr("tool.done"))
                status_bar = getattr(self, "statusBar", None)
                if callable(status_bar):
                    status_bar().showMessage(tr("tool.done"))

            worker.result.connect(done)
            worker.start()

        start(0)

    def _on_create_disk_image(self, *_):
        if not self._tool_ready():
            return
        dlg = DiskImageDialog("create", self)
        if dlg.exec() != QDialog.Accepted:
            return
        settings = dlg.result_settings()
        cmd = disk_image.build_create_image_cmd(
            self._tool_zpaq(),
            settings["archive"],
            settings["source"],
            password=settings.get("password"),
        )
        if not disk_image.is_admin():
            status_bar = getattr(self, "statusBar", None)
            if callable(status_bar):
                status_bar().showMessage(tr("diskimg.note_admin"))
        self._run_tool_steps(
            [{"cmd": cmd, "title": tr("diskimg.title_create")}],
            tr("diskimg.title_create"),
        )

    def _on_create_whole_pc(self, *_):
        if not self._tool_ready():
            return
        dlg = DiskImageDialog("whole", self)
        if dlg.exec() != QDialog.Accepted:
            return
        settings = dlg.result_settings()
        cmd = disk_image.build_create_whole_pc_cmd(
            self._tool_zpaq(),
            settings["archive"],
            password=settings.get("password"),
            all_partitions=settings.get("all_partitions", False),
        )
        self._run_tool_steps(
            [{"cmd": cmd, "title": tr("diskimg.title_whole")}],
            tr("diskimg.title_whole"),
        )

    def _export_disk_image(self, whole: bool):
        if not self._tool_ready():
            return
        dlg = DiskImageDialog(
            "export_whole" if whole else "export",
            self,
            archive=self._tool_current_archive(),
        )
        if dlg.exec() != QDialog.Accepted:
            return
        settings = dlg.result_settings()
        cmd = disk_image.build_export_image_cmd(
            self._tool_zpaq(),
            settings["archive"],
            settings["target"],
            until=settings.get("until"),
            raw=settings.get("raw", False),
            ssd=settings.get("ssd", False),
            force=settings.get("force", False),
            password=settings.get("password"),
            whole=whole,
        )
        title = tr("diskimg.title_export_whole" if whole else "diskimg.title_export")
        self._run_tool_steps([{"cmd": cmd, "title": title}], title)

    def _on_export_disk_image(self, *_):
        self._export_disk_image(False)

    def _on_export_whole_pc(self, *_):
        self._export_disk_image(True)

    def _on_sftp_upload(self, *_):
        if not self._tool_ready():
            return
        dlg = SftpDialog(self, local_file=self._tool_current_archive())
        if dlg.exec() != QDialog.Accepted:
            return
        s = dlg.result_settings()
        common = dict(
            host=s["host"],
            user=s["user"],
            password=s.get("password"),
            port=s.get("port", 22),
            ssh_key=s.get("ssh_key"),
            bandwidth=s.get("bandwidth"),
        )
        zpaq = self._tool_zpaq()
        steps = [
            {
                "cmd": sftp_ops.build_sftp_upload_cmd(
                    zpaq, s["local_file"], s["remote_dir"], **common
                ),
                "title": tr("sftp.title"),
                "status": tr("sftp.uploading"),
                "password": s.get("password"),
            }
        ]
        if s.get("verify"):
            steps.append(
                {
                    "cmd": sftp_ops.build_sftp_verify_cmd(
                        zpaq, s["local_file"], s["remote_dir"], **common
                    ),
                    "title": tr("sftp.title"),
                    "status": tr("sftp.verifying"),
                    "password": s.get("password"),
                }
            )
        self._run_tool_steps(steps, tr("sftp.title"))

    def _on_surface_test(self, *_):
        if not self._tool_ready():
            return
        dlg = SurfaceDialog(self)
        if dlg.exec() != QDialog.Accepted:
            return
        settings = dlg.result_settings()
        cmd = surface_ops.build_surface_cmd(self._tool_zpaq(), settings["target"])
        self._run_tool_steps(
            [{"cmd": cmd, "title": tr("surface.title")}],
            tr("surface.title"),
        )
