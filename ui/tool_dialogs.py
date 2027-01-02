from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
)

from core import disk_image, sftp_ops, surface_ops
from ui.i18n import tr


def _browse_row(edit: QLineEdit, title_key: str, save: bool = False, filters: str = "") -> QHBoxLayout:
    row = QHBoxLayout()
    row.addWidget(edit, 1)
    button = QPushButton("...")
    button.setFixedWidth(32)
    button.setAutoDefault(False)
    button.setDefault(False)

    def choose():
        title = tr(title_key)
        if save:
            path, _ = QFileDialog.getSaveFileName(edit, title, edit.text(), filters)
        else:
            path, _ = QFileDialog.getOpenFileName(edit, title, edit.text(), filters)
        if path:
            edit.setText(path)

    button.clicked.connect(choose)
    row.addWidget(button)
    return row


class DiskImageDialog(QDialog):
    """Создание образа раздела/диска или экспорт образа в виртуальный диск."""

    def __init__(self, mode: str = "create", parent=None, archive: str = "", target: str = ""):
        super().__init__(parent)
        self._mode = mode
        titles = {
            "create": "diskimg.title_create",
            "whole": "diskimg.title_whole",
            "export": "diskimg.title_export",
            "export_whole": "diskimg.title_export_whole",
        }
        self.setWindowTitle(tr(titles.get(mode, "diskimg.title_create")))
        self.setMinimumWidth(560)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)
        form = QFormLayout()
        form.setSpacing(8)

        self._source_combo = None
        self._all_check = None
        self._target_edit = None
        self._until_spin = None
        self._raw_check = None
        self._ssd_check = None
        self._force_check = None

        if mode == "create":
            self._source_combo = QComboBox()
            self._source_combo.setEditable(True)
            drives = disk_image.list_drive_letters() or ["C:"]
            self._source_combo.addItems(drives)
            self._source_combo.setCurrentText(drives[0])
            form.addRow(tr("diskimg.source"), self._source_combo)

        if mode == "whole":
            self._all_check = QCheckBox(tr("diskimg.all_partitions"))
            form.addRow("", self._all_check)

        self._archive_edit = QLineEdit(str(archive or ""))
        self._archive_edit.setPlaceholderText("D:/backups/image.zpaq")
        if mode in ("create", "whole"):
            form.addRow(
                tr("diskimg.archive"),
                _browse_row(
                    self._archive_edit,
                    "diskimg.archive_browse_title",
                    save=True,
                    filters="ZPAQ (*.zpaq);;All files (*)",
                ),
            )
        else:
            form.addRow(
                tr("diskimg.archive"),
                _browse_row(
                    self._archive_edit,
                    "diskimg.archive_browse_title",
                    filters="ZPAQ (*.zpaq);;All files (*)",
                ),
            )

        self._password_edit = QLineEdit()
        self._password_edit.setEchoMode(QLineEdit.EchoMode.Password)
        form.addRow(tr("diskimg.password"), self._password_edit)

        if mode in ("export", "export_whole"):
            self._target_edit = QLineEdit(str(target or ""))
            self._target_edit.setPlaceholderText("D:/backups/image.vhdx")
            form.addRow(
                tr("diskimg.target"),
                _browse_row(
                    self._target_edit,
                    "diskimg.target_browse_title",
                    save=True,
                    filters=(
                        "Virtual disk (*.vhdx *.vhd *.vmdk *.raw *.img *.bin);;"
                        "All files (*)"
                    ),
                ),
            )
            self._until_spin = QSpinBox()
            self._until_spin.setRange(0, 999999)
            self._until_spin.setSpecialValueText(tr("diskimg.until_latest"))
            self._until_spin.setValue(0)
            form.addRow(tr("diskimg.until"), self._until_spin)
            self._raw_check = QCheckBox(tr("diskimg.raw"))
            self._ssd_check = QCheckBox(tr("diskimg.ssd"))
            self._force_check = QCheckBox(tr("diskimg.force"))
            form.addRow("", self._raw_check)
            form.addRow("", self._ssd_check)
            form.addRow("", self._force_check)

        layout.addLayout(form)

        note_key = {
            "create": "diskimg.note_create",
            "whole": "diskimg.note_whole",
            "export": "diskimg.note_export",
            "export_whole": "diskimg.note_export",
        }.get(mode, "diskimg.note_create")
        note = QLabel(tr(note_key))
        note.setWordWrap(True)
        layout.addWidget(note)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        for std in (QDialogButtonBox.StandardButton.Ok, QDialogButtonBox.StandardButton.Cancel):
            b = buttons.button(std)
            if b:
                b.setAutoDefault(False)
                b.setDefault(False)
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self._result = None

    def result_settings(self) -> dict:
        archive = self._archive_edit.text().strip()
        if not archive:
            raise disk_image.DiskImageError(tr("diskimg.archive_required"))
        password = self._password_edit.text() or None
        result = {
            "mode": self._mode,
            "archive": archive,
            "password": password,
        }
        if self._mode == "create":
            result["source"] = disk_image.normalize_drive(
                self._source_combo.currentText()
            )
        elif self._mode == "whole":
            result["all_partitions"] = bool(self._all_check.isChecked())
        else:
            result["target"] = disk_image.validate_export_target(
                self._target_edit.text()
            )
            result["until"] = int(self._until_spin.value()) or None
            result["raw"] = bool(self._raw_check.isChecked())
            result["ssd"] = bool(self._ssd_check.isChecked())
            result["force"] = bool(self._force_check.isChecked())
        return result

    def _on_accept(self):
        try:
            settings = self.result_settings()
        except disk_image.DiskImageError as exc:
            QMessageBox.warning(self, self.windowTitle(), str(exc))
            return
        if self._mode in ("export", "export_whole"):
            target = Path(settings["target"])
            if target.exists() and not settings.get("force"):
                answer = QMessageBox.question(
                    self,
                    tr("diskimg.overwrite_title"),
                    tr("diskimg.overwrite_ask").format(path=str(target)),
                )
                if answer != QMessageBox.StandardButton.Yes:
                    return
                settings["force"] = True
        self._result = settings
        self.accept()


class SftpDialog(QDialog):
    """Загрузка архива на SFTP-сервер."""

    def __init__(self, parent=None, local_file: str = ""):
        super().__init__(parent)
        self.setWindowTitle(tr("sftp.title"))
        self.setMinimumWidth(560)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)
        form = QFormLayout()
        form.setSpacing(8)

        self._local_edit = QLineEdit(str(local_file or ""))
        self._local_edit.setPlaceholderText("D:/backups/archive.zpaq")
        form.addRow(
            tr("sftp.local"),
            _browse_row(
                self._local_edit,
                "sftp.local_browse_title",
                filters="ZPAQ (*.zpaq);;All files (*)",
            ),
        )

        self._host_edit = QLineEdit()
        self._host_edit.setPlaceholderText("backup.example.com")
        form.addRow(tr("sftp.host"), self._host_edit)

        self._port_spin = QSpinBox()
        self._port_spin.setRange(1, 65535)
        self._port_spin.setValue(22)
        form.addRow(tr("sftp.port"), self._port_spin)

        self._user_edit = QLineEdit()
        form.addRow(tr("sftp.user"), self._user_edit)

        self._password_edit = QLineEdit()
        self._password_edit.setEchoMode(QLineEdit.EchoMode.Password)
        form.addRow(tr("sftp.password"), self._password_edit)

        self._ssh_edit = QLineEdit()
        self._ssh_edit.setPlaceholderText("C:/Users/me/.ssh/id_ed25519")
        form.addRow(
            tr("sftp.ssh_key"),
            _browse_row(
                self._ssh_edit,
                "sftp.ssh_browse_title",
                filters="Keys (*.pem *.key *.ppk);;All files (*)",
            ),
        )

        self._remote_edit = QLineEdit()
        self._remote_edit.setPlaceholderText("/home/backup/archives/")
        form.addRow(tr("sftp.remote_dir"), self._remote_edit)

        self._bandwidth_edit = QLineEdit()
        self._bandwidth_edit.setPlaceholderText("5m")
        form.addRow(tr("sftp.bandwidth"), self._bandwidth_edit)

        self._verify_check = QCheckBox(tr("sftp.verify_after"))
        self._verify_check.setChecked(True)
        form.addRow("", self._verify_check)

        layout.addLayout(form)

        note = QLabel(tr("sftp.note"))
        note.setWordWrap(True)
        layout.addWidget(note)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        for std in (QDialogButtonBox.StandardButton.Ok, QDialogButtonBox.StandardButton.Cancel):
            b = buttons.button(std)
            if b:
                b.setAutoDefault(False)
                b.setDefault(False)
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self._result = None

    def result_settings(self) -> dict:
        settings = {
            "local_file": self._local_edit.text().strip(),
            "host": self._host_edit.text().strip(),
            "port": int(self._port_spin.value()),
            "user": self._user_edit.text().strip(),
            "password": self._password_edit.text() or None,
            "ssh_key": self._ssh_edit.text().strip() or None,
            "remote_dir": self._remote_edit.text().strip(),
            "bandwidth": self._bandwidth_edit.text().strip() or None,
            "verify": bool(self._verify_check.isChecked()),
        }
        missing = sftp_ops.validate_settings(
            host=settings["host"],
            user=settings["user"],
            local_file=settings["local_file"],
            remote_dir=settings["remote_dir"],
            password=settings["password"],
            ssh_key=settings["ssh_key"],
        )
        if missing:
            raise sftp_ops.SftpError(
                tr("sftp.missing_fields").format(fields=", ".join(missing))
            )
        return settings

    def _on_accept(self):
        try:
            settings = self.result_settings()
        except sftp_ops.SftpError as exc:
            QMessageBox.warning(self, self.windowTitle(), str(exc))
            return
        self._result = settings
        self.accept()


class SurfaceDialog(QDialog):
    """Тест поверхности диска или флешки (только чтение)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("surface.title"))
        self.setMinimumWidth(460)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)

        form = QFormLayout()
        self._target_combo = QComboBox()
        self._target_combo.setEditable(True)
        drives = disk_image.list_drive_letters() or ["C:"]
        self._target_combo.addItems(drives)
        self._target_combo.setCurrentText(drives[0])
        form.addRow(tr("surface.target"), self._target_combo)
        layout.addLayout(form)

        note = QLabel(tr("surface.note"))
        note.setWordWrap(True)
        layout.addWidget(note)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        for std in (QDialogButtonBox.StandardButton.Ok, QDialogButtonBox.StandardButton.Cancel):
            b = buttons.button(std)
            if b:
                b.setAutoDefault(False)
                b.setDefault(False)
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self._result = None

    def result_settings(self) -> dict:
        target = surface_ops.normalize_surface_target(
            self._target_combo.currentText()
        )
        return {"target": target}

    def _on_accept(self):
        try:
            settings = self.result_settings()
        except surface_ops.SurfaceError as exc:
            QMessageBox.warning(self, self.windowTitle(), str(exc))
            return
        self._result = settings
        self.accept()
