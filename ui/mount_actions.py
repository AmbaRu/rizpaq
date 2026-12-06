                       

from __future__ import annotations

import tempfile
from pathlib import Path

from PySide6.QtWidgets import QDialog, QMessageBox

from core import mount as M
from ui.i18n import tr
from ui.mount_dialog import MountDialog
from workers.mount_worker import MountWorker
from workers.winfsp_worker import WinFspDownloadWorker


class MountActionsMixin:
    pass

                                                                           
    def _mount_archive_path(self, archive=None):
        return str(archive or getattr(self, "archive_path", None) or "")

    def _start_mount_worker(self, worker: MountWorker) -> None:
        pass
        workers = getattr(self, "_workers", None)
        if workers is None:
            worker.start()
            return
        cleanup = getattr(self, "_cleanup_worker", None)
        if callable(cleanup):
            worker.finished.connect(lambda w=worker: cleanup(w))
        workers.append(worker)
        worker.start()

    def _mount_preflight(self, zpaq_bin: str,
                         require_winfsp: bool = True) -> bool:
                                                                       
                                                                 
        winfsp = M.winfsp_ok(zpaq_bin or None)
        engine = M.engine_supports_mount(zpaq_bin) if zpaq_bin else False
                                                                     
                                                                         
                                    
        code = M.environment_problem(
            winfsp_ok=True if not require_winfsp else winfsp,
            engine_ok=engine,
        )
        if not code:
            return True
        QMessageBox.warning(
            self, tr("mount.title"), tr(M.problem_locale_key(code))
        )
        return False

                                                                           
    def _on_mount_archive(self, archive=None, mode: str = "latest") -> None:
        arc = self._mount_archive_path(archive)
        if not arc:
            QMessageBox.information(self, tr("mount.title"), tr("mount.archive_required"))
            return
        zpaq = str(getattr(self, "zpaq_bin", "") or "")
        if not self._mount_preflight(zpaq, require_winfsp=False):
            return

        dlg = MountDialog(self, archive=arc, initial_mode=mode, zpaq_bin=zpaq)
        if dlg.exec() != QDialog.Accepted:
            return
        s = dlg.result_settings()
        cmd = M.build_mount_cmd(
            zpaq, arc, s["mountpoint"], mode=s["mode"],
            until=s["until"], range_=s["range"],
            password=s["password"], profile=s["profile"],
        )
        worker = MountWorker(cmd, detached=not s["unmount_on_exit"], parent=self)
        worker.mounted.connect(
            lambda pid, created, s=s, a=arc, w=worker:
            self._on_mount_started(pid, created, a, s, w.log_path)
        )
        worker.failed.connect(
            lambda text: QMessageBox.warning(self, tr("mount.title"), text)
        )
        self._start_mount_worker(worker)

    def _on_mount_all(self, archive=None):
        self._on_mount_archive(archive, mode="all")

    def _on_mount_until(self, archive=None):
        self._on_mount_archive(archive, mode="until")

    def _on_mount_range(self, archive=None):
        self._on_mount_archive(archive, mode="range")

    def _on_mount_started(self, pid: int, created: int, archive: str,
                          settings: dict, log_path: str = "") -> None:
        M.add_mount({
            "pid": int(pid),
            "created": int(created or 0),
            "archive": str(archive),
            "mountpoint": settings["mountpoint"],
            "unmount_on_exit": bool(settings["unmount_on_exit"]),
            "log": str(log_path or ""),
        })
        self.statusBar().showMessage(
            tr("mount.started", path=settings["mountpoint"])
        )

    def _on_mount_test(self, archive=None) -> None:
        arc = self._mount_archive_path(archive)
        if not arc:
            QMessageBox.information(self, tr("mount.title"), tr("mount.archive_required"))
            return
        zpaq = str(getattr(self, "zpaq_bin", "") or "")
        if not self._mount_preflight(zpaq):
            return
        cmd = M.build_mount_cmd(
            zpaq, arc, suggest_test_point(arc), profile=M.DEFAULT_PROFILE
        ) + ["-test"]
        worker = MountWorker(cmd, test_only=True, parent=self)
        worker.output.connect(self._on_mount_test_output)
        worker.failed.connect(
            lambda text: QMessageBox.warning(self, tr("mount.title"), text)
        )
        self._start_mount_worker(worker)

    def _on_mount_test_output(self, output: str) -> None:
        text = (output or "").strip()
        ok = "mount test: OK" in text or "Mount test: OK" in text
        title = tr("mount.test_ok") if ok else tr("mount.test_failed")
        QMessageBox.information(self, tr("mount.title"), title + "\n\n" + text[-1500:])
        self.statusBar().showMessage(title)

                                                                          
    def _on_unmount(self, archive=None) -> None:
                                                                      
                                                                
        mounts = M.prune_mounts()
        arc = self._mount_archive_path(archive)
        if arc:
            mounts = [m for m in mounts
                      if str(m.get("archive", "")).lower() == arc.lower()]
        if not mounts:
            QMessageBox.information(self, tr("mount.title"), tr("mount.no_mounts"))
            return
        if len(mounts) > 1:
            from PySide6.QtWidgets import QInputDialog

            item = None

            labels = [str(m.get("mountpoint", "")) for m in mounts]
            chosen, ok = QInputDialog.getItem(
                self, tr("mount.title"), tr("mount.mountpoint"), labels, 0, False
            )
            if not ok:
                return
            item = next((m for m in mounts if str(m.get("mountpoint", "")) == chosen), None)
        else:
            item = mounts[0]
        if item is None:
            return
        answer = QMessageBox.question(
            self, tr("mount.title"),
            tr("mount.confirm_unmount", path=str(item.get("mountpoint", ""))),
            QMessageBox.Yes | QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return
        self._unmount_item(item)

    def _unmount_item(self, item: dict) -> bool:
        ok = M.terminate_mount(
            int(item.get("pid") or 0),
            item.get("archive", ""),
            item.get("mountpoint", ""),
            int(item.get("created") or 0),
        )
        M.remove_mount(int(item.get("pid") or 0))
        log = str(item.get("log") or "")
        if log:
            try:
                Path(log).unlink(missing_ok=True)
            except OSError:
                pass
        if ok:
            self.statusBar().showMessage(
                tr("mount.stopped", path=str(item.get("mountpoint", "")))
            )
        else:
                                                                       
                                                            
            self.statusBar().showMessage(
                tr("mount.not_running", path=str(item.get("mountpoint", "")))
            )
        return ok

    def _unmount_on_exit(self) -> None:
        for item in M.prune_mounts():
            if item.get("unmount_on_exit"):
                self._unmount_item(item)
                                                                      
                                                                       
                                                                     
        for worker in list(getattr(self, "_workers", []) or []):
            if not isinstance(worker, MountWorker):
                continue
            cmd = list(getattr(worker, "cmd", []) or [])
            pid = int(getattr(worker, "pid", 0) or 0)
            if not pid or worker.detached or len(cmd) < 4:
                continue
            M.terminate_mount(
                pid, cmd[2], cmd[3], int(getattr(worker, "created", 0) or 0)
            )

                                                                           
    def _on_install_winfsp(self) -> None:
        answer = QMessageBox.question(
            self, tr("mount.title"), tr("mount.install_confirm"),
            QMessageBox.Yes | QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return
        self.statusBar().showMessage(tr("mount.downloading_winfsp"))
        worker = WinFspDownloadWorker(parent=self)
        worker.done.connect(self._install_winfsp_msi)
        worker.failed.connect(
            lambda text: QMessageBox.warning(
                self, tr("mount.title"),
                tr("mount.install_failed") + "\n" + str(text),
            )
        )
        self._start_mount_worker(worker)

    def _install_winfsp_msi(self, msi: str) -> None:
        ok = M.install_winfsp_elevated(msi)
        if ok:
            self.statusBar().showMessage(tr("mount.install_ok"))
            QMessageBox.information(
                self, tr("mount.title"), tr("mount.install_ok")
            )
        else:
            QMessageBox.warning(
                self, tr("mount.title"), tr("mount.install_failed")
            )


def suggest_test_point(archive: str) -> str:
    pass
    base = Path(tempfile.gettempdir()) / ("rizpaq_test_" + M.safe_volume_name(archive))
    point = base
    i = 2
    while point.exists():
        point = Path(str(base) + str(i))
        i += 1
    return str(point)
