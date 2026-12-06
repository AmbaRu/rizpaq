                       

from __future__ import annotations

import tempfile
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
    QPushButton,
    QRadioButton,
    QVBoxLayout,
)

from core import mount as M
from ui.i18n import tr

MODE_KEYS = (
    ("mount.mode.latest", "latest"),
    ("mount.mode.all", "all"),
    ("mount.mode.until", "until"),
    ("mount.mode.range", "range"),
)
PROFILE_KEYS = (
    "mount.profile.plain",
    "mount.profile.network",
    "mount.profile.ntfs",
)


def suggest_mountpoint(archive: object) -> str:
    pass
    base = Path(tempfile.gettempdir()) / ("rizpaq_" + M.safe_volume_name(archive))
    point = base
    i = 2
    while point.exists():
        point = Path(str(base) + str(i))
        i += 1
    return str(point)


class MountDialog(QDialog):
    def __init__(self, parent=None, archive: str = "",
                 initial_mode: str = "latest", zpaq_bin: str = ""):
        super().__init__(parent)
        self.archive = str(archive or "")
        self._zpaq_bin = str(zpaq_bin or "")
        self.setWindowTitle(tr("mount.title"))
        self.setMinimumWidth(520)

        root = QVBoxLayout(self)
        form = QFormLayout()

        self._mode_combo = QComboBox(self)
        for key, value in MODE_KEYS:
            self._mode_combo.addItem(tr(key), value)
        idx = self._mode_combo.findData(initial_mode)
        if idx >= 0:
            self._mode_combo.setCurrentIndex(idx)
        form.addRow(tr("mount.mode"), self._mode_combo)

        self._until_edit = QLineEdit(self)
        self._until_edit.setPlaceholderText(tr("mount.until_hint"))
        form.addRow(tr("mount.mode.until"), self._until_edit)
        self._range_edit = QLineEdit(self)
        self._range_edit.setPlaceholderText(tr("mount.range_hint"))
        form.addRow(tr("mount.mode.range"), self._range_edit)

        point_row = QHBoxLayout()
        self._point_edit = QLineEdit(suggest_mountpoint(self.archive), self)
        point_row.addWidget(self._point_edit)
        self._browse_btn = QPushButton(tr("mount.browse"), self)
        self._browse_btn.clicked.connect(self._on_browse)
        point_row.addWidget(self._browse_btn)
        form.addRow(tr("mount.mountpoint"), point_row)

        kind_row = QHBoxLayout()
        self._folder_rb = QRadioButton(tr("mount.folder"), self)
        self._letter_rb = QRadioButton(tr("mount.letter"), self)
        self._folder_rb.setChecked(True)
        if not M.is_admin():
                                                                    
                                                     
            self._letter_rb.setEnabled(False)
            self._letter_rb.setToolTip(tr("mount.letter_needs_admin"))
        kind_row.addWidget(self._folder_rb)
        kind_row.addWidget(self._letter_rb)
        form.addRow("", kind_row)
        self._folder_rb.toggled.connect(self._on_kind_changed)

        self._password_edit = QLineEdit(self)
        self._password_edit.setEchoMode(QLineEdit.Password)
        form.addRow(tr("mount.password"), self._password_edit)

        self._profile_combo = QComboBox(self)
        for key in PROFILE_KEYS:
            self._profile_combo.addItem(tr(key))
        self._profile_combo.setCurrentIndex(1)                               
        form.addRow(tr("mount.profile"), self._profile_combo)
        self._profile_combo.currentIndexChanged.connect(self._on_profile_changed)

        self._profile_warning = QLabel(self)
        self._profile_warning.setWordWrap(True)
        form.addRow("", self._profile_warning)

        self._unmount_cb = QCheckBox(tr("mount.unmount_on_exit"), self)
        self._unmount_cb.setChecked(True)
        form.addRow("", self._unmount_cb)

        root.addLayout(form)

        if not M.winfsp_ok(zpaq_bin or None):
            self._install_btn = QPushButton(tr("mount.install_winfsp"), self)
            self._install_btn.clicked.connect(self._on_install_requested)
            root.addWidget(self._install_btn)
        else:
            self._install_btn = None

        buttons = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel, self
        )
        buttons.accepted.connect(self._validate_and_accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

        self._on_profile_changed()
        self._on_mode_changed()
        self._mode_combo.currentIndexChanged.connect(self._on_mode_changed)

                                                                            
    def _on_browse(self):
        parent = Path(self._point_edit.text()).parent
        start = str(parent) if parent.is_dir() else str(Path(tempfile.gettempdir()))
        chosen = QFileDialog.getExistingDirectory(
            self, tr("mount.mountpoint"), start
        )
        if chosen:
            self._point_edit.setText(
                str(Path(chosen) / ("rizpaq_" + M.safe_volume_name(self.archive)))
            )
            self._folder_rb.setChecked(True)

    def _on_kind_changed(self, folder_checked: bool):
        if folder_checked:
            self._point_edit.setText(suggest_mountpoint(self.archive))
        else:
            letter = M.first_free_drive_letter()
            if letter:
                self._point_edit.setText(letter)
        self._on_profile_changed()

    def _on_mode_changed(self):
        mode = self._mode_combo.currentData()
        self._until_edit.setEnabled(mode == "until")
        self._range_edit.setEnabled(mode == "range")

    def _on_profile_changed(self):
        profile = M.PROFILES[self._profile_combo.currentIndex()]
        if profile == M.PROFILE_NTFS:
            text = tr("mount.ntfs_warning")
        elif profile == M.PROFILE_NETWORK and self._folder_rb.isChecked():
                                                                        
                                                                 
            text = tr("mount.folder_profile_hint")
        else:
            text = ""
        self._profile_warning.setText(text)

    def _on_install_requested(self):
                                                                 
                                                                        
        handler = getattr(self.parent(), "_on_install_winfsp", None)
        if callable(handler):
            handler()
        else:
            self.accept()

    def _validate_and_accept(self):
        from PySide6.QtWidgets import QMessageBox

        mode = self._mode_combo.currentData()
        if mode == "until" and not self._until_edit.text().strip():
            QMessageBox.warning(
                self, tr("mount.title"), tr("mount.value_required")
            )
            return
        if mode == "range" and not self._range_edit.text().strip():
            QMessageBox.warning(
                self, tr("mount.title"), tr("mount.value_required")
            )
            return
        point = self._point_edit.text().strip()
        code = M.mount_problem(
            point,
            winfsp_ok=M.winfsp_ok(self._zpaq_bin or None),
            engine_ok=True,
            admin=M.is_admin(),
        )
        if code:
            QMessageBox.warning(
                self, tr("mount.title"), tr(M.problem_locale_key(code))
            )
            return
        self.accept()

    def result_settings(self) -> dict:
        return {
            "archive": self.archive,
            "mountpoint": self._point_edit.text().strip(),
            "mode": self._mode_combo.currentData(),
            "until": self._until_edit.text().strip(),
            "range": self._range_edit.text().strip(),
            "profile": M.PROFILES[self._profile_combo.currentIndex()],
            "password": self._password_edit.text(),
            "unmount_on_exit": self._unmount_cb.isChecked(),
        }
