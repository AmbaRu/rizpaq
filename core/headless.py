



















































































from __future__ import annotations

import os
import shutil
import tempfile
from contextlib import nullcontext
from datetime import datetime
from pathlib import Path

                                                                      
              
from core.password_store import get_password, set_password
from core import password_change
from core.catalog_check import is_warning
from core.copy_ops import copy_archive
from core import retention
from core import vss as vss_ops
from core.incomplete_archive import (
    incomplete_archive_action,
    incomplete_repair_plan,
)
from core.tasks import (
    ACTION_BACKUP,
    ACTION_CHECKPASSWORD,
    ACTION_CONSOLIDATE,
    ACTION_CROP,
    ACTION_INFO,
    ACTION_PASSWORD,
    ACTION_SFX,
    ACTION_TEST,
    CREATE_MODE_BACKUP,
    ContainerLockBusy,
    PAR2_REASON_BY_STATE,
    REASON_COPY_FAILED,
    REASON_PAR2_FAILED,
    REASON_SYNC_FAILED,
    TEST_MODE_SYNC,
    _now,
    load_container,
    update_container,
    update_job_meta,
    update_work,
    find_job,
    job_to_runnable_settings,
)
from core.paths import (
    archive_alias,
    backup_base,
    backup_index_path,
    backup_mask,
    is_backup_set,
    multipart_base,
)
from core.zpaq_cli import (
    archive_exists,
    looks_like_busy_error,
    resolve_checksize,
)
from core.verbose_log import write_archive_log

_HEADLESS_OPS = ("--test", "--extract-here", "--create", "--task")


def is_headless_op(args: list) -> bool:
    pass







    if not args:
        return False
    return str(args[0]).strip() in _HEADLESS_OPS


def _init_language() -> None:
    pass





    try:
        from ui.config_bridge import _load_cfg
        from ui.i18n import detect_language, set_language

        cfg = _load_cfg()
        lang = getattr(cfg, "language", None)
        if not lang:
            lang = detect_language()
        set_language(lang, notify=False)
    except Exception:
        pass


def _zpaq_bin():
    pass







    zpaq = os.environ.get("ZPAQ_BIN")
    if zpaq:
        return zpaq
    try:
        from core.config import load as _load_cfg

        cfg = _load_cfg()
        if getattr(cfg, "zpaq_path", None) and os.path.isfile(cfg.zpaq_path):
            return cfg.zpaq_path
    except Exception:
        pass
    return "zpaqfranz"


def _make_progress_window(title: str):
    pass






    from PySide6.QtWidgets import QDialog, QVBoxLayout

    from ui.extract_progress import ExtractProgressBar

    class _HeadlessProgress(QDialog):
        def __init__(self, t: str):
            super().__init__()
            self.setWindowTitle(t)
            self.setModal(False)
            layout = QVBoxLayout(self)
            layout.setContentsMargins(0, 0, 0, 0)
            layout.setSpacing(0)
            self.bar = ExtractProgressBar()
            layout.addWidget(self.bar)
            self.resize(560, 110)
            self.bar.setVisible(True)
            self.bar.setFixedHeight(80)

    return _HeadlessProgress(title)


def run_headless(args: list) -> int:
    pass
    _init_language()
    op = str(args[0]).strip()
    if op == "--test":
        if len(args) < 2:
            return 1
        return _headless_test(str(args[1]))
    if op == "--extract-here":
        if len(args) < 2:
            return 1
        return _headless_extract_here(str(args[1]))
    if op == "--create":
        sources = [str(a) for a in args[1:] if str(a).strip()]
        if not sources:
            return 1
        return _headless_create(sources)
    if op == "--task":
                                                                   
                                                                         
                                             
        return _headless_task(list(args[1:]))
    return 1


                                                                   
def _headless_test(archive: str) -> int:
    from PySide6.QtWidgets import QApplication, QMessageBox

    from ui.archive_actions import offer_latin_rename
    from ui.i18n import tr
    from workers import ZpaqWorker

    archive = offer_latin_rename(archive, None)
    if not archive:
        return 0

    zpaq = _zpaq_bin()
                                                                       
                                                                    
                                                                        
                                  
    backup = is_backup_set(archive)
    password = get_password(archive)
    if not password and backup:
        for key in (backup_base(archive), archive_alias(archive)):
            password = get_password(key)
            if password:
                break
    cmd = [zpaq, "testbackup", backup_base(archive)] if backup \
        else [zpaq, "t", archive]
    if password:
        cmd += ["-key", password]

    win = _make_progress_window(tr("test.title"))
    win.show()
    win.bar.begin_file(Path(archive).name)

    def on_result(result):
        rc = result.get("rc", 1)
        output = result.get("output", "") or ""
        ok = rc == 0
        try:
            win.bar.finish(ok, 0, Path(archive).name)
        except Exception:
            pass
        name = Path(archive).name
        if ok:
            QMessageBox.information(win, tr("test.title"), tr("test.ok", name=name))
        else:
            tail = output.strip()[-2000:]
            QMessageBox.warning(
                win, tr("test.title"), tr("test.fail", name=name) + "\n\n" + tail
            )
        QApplication.quit()

    worker = ZpaqWorker("test", cmd, {"path": archive})
    worker.result.connect(on_result)
    try:
        worker.percent.connect(win.bar.set_percent)
    except Exception:
        pass
    worker.start()
    return QApplication.instance().exec()


                                                                           
def _headless_extract_here(archive: str) -> int:
    from PySide6.QtWidgets import QApplication, QMessageBox

    from ui.archive_actions import offer_latin_rename
    from ui.i18n import tr
    from workers import ExtractFolderBatchWorker

    archive = offer_latin_rename(archive, None)
    if not archive:
        return 0

    zpaq = _zpaq_bin()
                                                                      
    backup = is_backup_set(archive)
    read_archive = archive_alias(archive) if backup else archive
    password = get_password(archive)
    if not password and backup:
        for key in (backup_base(archive), read_archive):
            password = get_password(key)
            if password:
                break
    dest = os.path.dirname(archive) or "."

    win = _make_progress_window(tr("menu.unpack"))
    win.show()
    win.bar.begin_file(Path(archive).name)

    def on_done(result):
        ok = bool(result.get("ok"))
        log = result.get("log", "") or ""
        try:
            win.bar.finish(ok, 0, dest)
        except Exception:
            pass
        if ok:
            QMessageBox.information(
                win,
                tr("menu.unpack"),
                tr("status.extract_folder_done", dest=dest),
            )
        else:
            tail = (log or tr("extract.dialog.extract_folder_error_fallback")).strip()[
                -2000:
            ]
            QMessageBox.warning(
                win, tr("extract.dialog.extract_folder_error_title"), tail
            )
        QApplication.quit()

    worker = ExtractFolderBatchWorker(
        zpaq, read_archive, password, "", None, dest
    )
    worker.done.connect(on_done)
    try:
        worker.percent.connect(win.bar.set_percent)
    except Exception:
        pass
    worker.start()
    return QApplication.instance().exec()


                                                                     
def _build_create_cmd(zpaq_bin, settings, srcs, dest, password):
    pass






























    create_mode = str(settings.get("create_mode") or "a").strip().lower()
    is_backup = create_mode == CREATE_MODE_BACKUP
    cmd = [zpaq_bin, "backup" if is_backup else "a", dest] + list(srcs)
                                                                    
                                                                  
                                                                          
                                                                        
                                                                
                                                                       
                                                                      
                                                               
    if "?" not in str(dest) and not is_backup:
        cmd.append("-open")
                                                                   
                                                                 
                                                                
                         
    cmd.append("-nolfast")
    for flag in settings.get("level", []) or []:
        cmd.append(flag)
    if settings.get("hash"):
        cmd.append(settings["hash"])
    comment = settings.get("comment")
    if comment:
        cmd += ["-comment", comment]
    for m in settings.get("only_masks", []) or []:
        cmd += ["-only", m]
    for m in settings.get("not_masks", []) or []:
        cmd += ["-not", m]
                                                                  
                                                                      
                                                                
    if settings.get("longpath") and not settings.get("vss"):
        if srcs and "*" not in srcs:
            cmd.append("-longpath")
    if settings.get("date"):
        cmd.append("-date")
    if settings.get("norecursion"):
        cmd.append("-norecursion")
    if settings.get("forcewindows"):
        cmd.append("-forcewindows")
    if settings.get("force_xls"):
        cmd.append("-xls")
    if settings.get("nochecksum"):
        cmd.append("-nochecksum")
    if settings.get("nodedup"):
        cmd.append("-nodedup")
    if settings.get("vss"):
        cmd.append("-vss")
                                                                      
                                                                            
                                                                   
                                                      
    checksize = resolve_checksize(
        settings.get("checkspace"), dest, is_update=archive_exists(dest)
    )
    if checksize:
        cmd += ["-checksize", checksize]
    if settings.get("noonedrive"):
        cmd.append("-onedrive")
    if settings.get("ignore"):
        cmd.append("-ignore")
    if settings.get("errorlog"):
        cmd += ["-errorlog", settings["errorlog"]]
    if settings.get("shutdown"):
        cmd.append("-shutdown")
                                                                        
                                                                      
                                    
    if settings.get("sfx") and not is_backup:
        cmd += ["-sfx", settings["sfx"]]
    if settings.get("chunk"):
        cmd += ["-chunk", settings["chunk"]]
    from core.job_options import append_before_key, job_extra_flags
    cmd = append_before_key(cmd, job_extra_flags(settings))
    if password:
        cmd += ["-key", password]
    return cmd


def _build_test_cmd(zpaq_bin, dest, password, test_mode, tmp_dir=None,
                    sources=None, settings=None):
    pass







































    mode = str(test_mode or "full").strip().lower()
                                                                       
                                                                      
                                                                    
                                                  
    backup = is_backup_set(dest)
    if backup and mode not in ("sync", "verify_fs"):
        cmd = [zpaq_bin, "testbackup", backup_base(dest)]
                                                                   
                                                                       
                                             
        if mode in ("checksum", "verify", "paranoid"):
            cmd.append("-verify")
        from core.job_options import append_before_key, test_extra_flags
        cmd = append_before_key(cmd, test_extra_flags(settings or {}, mode))
        if password:
            cmd += ["-key", password]
        return cmd

                                                                        
                                                 
    arc = archive_alias(dest) if backup else dest
    if mode == "verify_fs":
                                                                   
                                                                
                                                        
        cmd = [zpaq_bin, "v", arc]
    elif mode == "sync":
                                                             
                                                                    
                                                                     
                                                               
        cmd = [zpaq_bin, "sync", arc] + [str(s) for s in (sources or [])]
    else:
        cmd = [zpaq_bin, "t", arc]
        if mode == "checksum":
            cmd += ["-all", "-checksum"]
        elif mode == "verify":
            cmd += ["-verify"]
        elif mode == "paranoid":
            cmd += ["-verify", "-paranoid"]
            if tmp_dir:
                cmd += ["-to", str(tmp_dir)]
                                                                  
                                                   
    from core.job_options import append_before_key, test_extra_flags
    cmd = append_before_key(cmd, test_extra_flags(settings or {}, mode))
    if password:
        cmd += ["-key", password]
    return cmd


def _precheck_blocked_reason(settings: dict, dest: str) -> str:
    pass




















    if settings.get("only_masks") or settings.get("not_masks"):
        return "the work uses include/exclude masks"
                                                                 
                                                                        
    if settings.get("create_mode") == CREATE_MODE_BACKUP:
        return ""
    if settings.get("chunk"):
        return "the job writes a multi-volume archive"
    if "?" in str(dest):
        return "the archive is multi-volume"
    return ""


def _archive_is_empty(path) -> bool:
    pass






    try:
        p = Path(str(path))
        return p.is_file() and p.stat().st_size == 0
    except OSError:
        return False


                                                                    
                                                                   
                                                               
                                    
                                         
                                                                    
                             
SYNC_FATAL_MARKERS = ("66838!", "66839!", "39127!")


def sync_log_is_fatal(log) -> bool:
    pass
    text = str(log or "")
    return any(marker in text for marker in SYNC_FATAL_MARKERS)


def _continuous_precheck(zpaq_bin, dest, password, sources):
    pass

















    from core.zpaq_cli import run_zpaq

    cmd = _build_test_cmd(
        zpaq_bin, dest, password, TEST_MODE_SYNC, sources=sources
    )
    rc, log = run_zpaq(cmd)
    log = log or ""
    if rc == 0:
        return "skip", int(rc), log, cmd
    if sync_log_is_fatal(log):
        return "error", int(rc), log, cmd
    if rc in (1, 2):
        return "run", int(rc), log, cmd
    return "error", int(rc), log, cmd


def _headless_create(sources: list) -> int:
    pass






    from PySide6.QtWidgets import QApplication, QDialog, QMessageBox

    from core.archive_naming import default_dest as _default_dest
    from core.archive_naming import has_non_latin as _has_non_latin
    from core.archive_naming import make_latin_name as _make_latin_name
    from ui.archive_create_dialog import ArchiveCreateDialog
    from ui.i18n import tr
    from ui.qt_compat import YES_BUTTON, YES_NO_BUTTONS
    from workers import ZpaqWorker

    zpaq = _zpaq_bin()
    default_dest = _default_dest(sources[0])
    if _has_non_latin(Path(default_dest).stem):
        default_dest = _make_latin_name(default_dest, avoid_existing=False)

    dlg = ArchiveCreateDialog(sources, default_dest, parent=None)
    if dlg.exec() != QDialog.Accepted:
        return 0

    settings = dlg.result_settings()
    if not settings or not settings.get("dest"):
        return 0

    srcs = settings.get("sources") or sources
    if not srcs:
        return 0

                                                                   
                                                                    
                               
    if settings.get("vss"):
        code, bad = vss_ops.source_problem(srcs)
        if code:
            QMessageBox.warning(
                None,
                tr("create.vss_title"),
                tr(vss_ops.problem_locale_key(code), path=bad or "—"),
            )
            return 2
        if not vss_ops.is_admin():
            answer = QMessageBox.question(
                None,
                tr("create.vss_title"),
                tr("create.vss_admin_required"),
                YES_NO_BUTTONS,
            )
            if answer != YES_BUTTON:
                return 0
        if vss_ops.longpath_warning(settings):
            QMessageBox.information(
                None,
                tr("create.vss_title"),
                tr("create.vss_longpath_skipped"),
            )

    dest = settings["dest"]
    password = settings.get("password")

    if _has_non_latin(Path(dest).stem) and "?" not in dest:
        from core.paths import backup_set_exists

                                                                     
                                                               
        if not (settings.get("create_mode") == CREATE_MODE_BACKUP
                and backup_set_exists(dest)):
            new_dest = _make_latin_name(dest)
            ans = QMessageBox.question(
                None,
                tr("create.nonlatin_title"),
                tr(
                    "create.nonlatin_create_text",
                    old=Path(dest).name,
                    new=Path(new_dest).name,
                ),
                YES_NO_BUTTONS,
            )
            if ans != YES_BUTTON:
                return 0
            dest = new_dest

    if (settings.get("chunk")
            and settings.get("create_mode") != CREATE_MODE_BACKUP
            and "?" not in dest):
        p = Path(dest)
        dest = str(p.parent / (p.stem + "_????" + (p.suffix or ".zpaq")))

    cmd = _build_create_cmd(zpaq, settings, srcs, dest, password)

                                                                        
                                                                
                                                                 
    if settings.get("create_mode") == CREATE_MODE_BACKUP:
        from core.paths import backup_set_exists

        existed_before = backup_set_exists(dest)
    else:
        existed_before = Path(dest).is_file()

    win = _make_progress_window(tr("create.dialog_title"))
    win.show()
    win.bar.begin_file(Path(dest).name)

    def on_result(result):
        rc = result.get("rc", 1)
        output = result.get("output", "") or ""
                                                                     
                                                                        
                                                          
        busy = looks_like_busy_error(output)
        ok = rc in (0, 1) and not busy
        try:
            win.bar.finish(ok, 0, Path(dest).name)
        except Exception:
            pass
        if ok:
            if password:
                set_password(dest, password)
            if rc == 1:
                QMessageBox.warning(
                    win,
                    tr("create.warn_title"),
                    tr("create.warn_text", name=Path(dest).name)
                    + "\n\n" + output.strip()[-2000:],
                )
            else:
                QMessageBox.information(
                    win,
                    tr("create.dialog_title"),
                    tr("create.done", name=Path(dest).name),
                )
        elif busy:
                                                              
                                                    
            QMessageBox.information(
                win,
                tr("create.busy_title"),
                tr("create.busy_text", name=Path(dest).name),
            )
        else:
            tail = output.strip()[-2000:]
            QMessageBox.warning(win, tr("create.error_title"), tail)
            _handle_incomplete_headless(
                win, dest, existed_before, output, password)
        QApplication.quit()

    worker = ZpaqWorker("create", cmd, {"dest": dest, "password": password})
    worker.result.connect(on_result)
    try:
        worker.percent.connect(win.bar.set_percent)
    except Exception:
        pass
    worker.start()
    return QApplication.instance().exec()


def _handle_incomplete_headless(win, dest, existed_before, output,
                                password=None):
    pass









    from PySide6.QtWidgets import QMessageBox

    from ui.i18n import tr

    action = incomplete_archive_action(dest, existed_before)
    if action["action"] == "none":
        return
    name = Path(dest).name
    if action["action"] == "delete":
        try:
            Path(dest).unlink()
        except OSError as exc:
            QMessageBox.warning(
                win,
                tr("create.error_title"),
                tr("create.incomplete_delete_error", name=name, error=str(exc)),
            )
            return
        QMessageBox.information(
            win,
            tr("create.incomplete_title"),
            tr("create.incomplete_deleted", name=name),
        )
        return
    plan = incomplete_repair_plan(dest, password)
    tail = (output or "").strip()[-2000:]
    text = tr("create.incomplete_text")
    if tail:
        text += "\n\n" + tail
    if plan.get("needs_password"):
        text += "\n\n" + tr("create.incomplete_repair_encrypted")
    QMessageBox.warning(
        win,
        tr("create.incomplete_title"),
        text,
    )


                                                                                 
def _write_temp_error(text: str) -> None:
    pass






    try:
        temp_log = Path(tempfile.gettempdir()) / "rizpaq_task_error.log"
        with open(temp_log, "a", encoding="utf-8") as f:
            f.write(f"--- Rizpaq task error {datetime.now().isoformat(timespec='seconds')} ---\n")
            f.write(text)
            if not text.endswith("\n"):
                f.write("\n")
            f.write("=" * 50 + "\n\n")
    except Exception:
        pass


def _headless_par2_verify(dest: str) -> tuple:
    pass













    from core import par2_ops

    par2_bin = par2_ops.find_par2()
    if not par2_bin:
        return 1, "[par2] par2.exe не найден, проверка невозможна\n", par2_ops.STATE_FAILED

    if "?" in str(dest) or is_backup_set(dest):
        from core import multipart_par2

        res = multipart_par2.verify(par2_bin, dest)
        return (0 if res["ok"] else 1), res["log"], res["state"]

    par2_path = par2_ops.par2_main_name(dest)
    if not os.path.isfile(par2_path):
        return 1, (
            "[par2] набор не создан рядом с архивом — проверять нечего\n"
            f"[par2] ожидался файл: {par2_path}\n"
        ), par2_ops.STATE_MISSING

    res = par2_ops.verify_parset(par2_bin, par2_path)

    tail = [ln for ln in (res.log or "").splitlines() if ln.strip()]
    body = "\n".join(tail[-12:]) if tail else ""

    if res.state == par2_ops.STATE_OK:
        return 0, (
            "[par2] набор проверен, архив цел\n"
            f"[par2] защищает {res.recorded_size} байт\n"
        ), res.state
    if res.state == par2_ops.STATE_DAMAGED:
                                                                  
                                                                     
                                                                        
                                                                        
                           
        return 0, (
            "[par2] АРХИВ ПОВРЕЖДЁН, восстановление возможно\n" + body + "\n"
        ), res.state
    if res.state == par2_ops.STATE_UNREPAIRABLE:
                                                                 
                                                                   
                                                             
        return 1, (
            "[par2] АРХИВ ПОВРЕЖДЁН, ИЗБЫТОЧНОСТИ НЕ ХВАТИТ — "
            "ВОССТАНОВЛЕНИЕ НЕВОЗМОЖНО\n" + body + "\n"
        ), res.state

    reason = {
        par2_ops.STATE_MISSING: "набор не найден",
        par2_ops.STATE_BROKEN: "набор повреждён и не читается",
    }.get(res.state, "проверка не удалась")
    return 1, f"[par2] {reason}\n" + body + "\n", res.state


def _headless_par2(rzp_path: str, work: dict, job: dict,
                    dest: str, settings: dict) -> tuple:
    pass
















    from core import par2_ops

    header = "\n[par2] создание набора защиты от повреждений\n"

    par2_bin = par2_ops.find_par2()
    if not par2_bin:
        return False, header + "par2.exe не найден, набор не создан\n"

    options = settings.get("par2_options")
    options = dict(options) if isinstance(options, dict) else {}
    known_size = work.get("par2_size")
    if not isinstance(known_size, int):
        known_size = None

                                                                        
                                                                    
    if "?" in str(dest) or is_backup_set(dest):
        from core import multipart_par2

        try:
            res = multipart_par2.protect(par2_bin, dest, options)
        except Exception as exc:
            return False, header + f"ошибка набора: {type(exc).__name__}: {exc}\n"
        note = (
            "\n[par2] защита по томам: создано %d, обновлено %d, "
            "пропущено %d\n" % (
                res["created"], res["refreshed"], res["skipped"]
            )
        ) + res["log"]
        return res["ok"], header + note

    try:
        res = par2_ops.refresh_par2_set(
            par2_bin,
            dest,
            redundancy=options.get("redundancy") or 5,
            memory_mb=options.get("memory_mb"),
            threads=options.get("threads"),
            block_size=options.get("block_size"),
            recursion=bool(options.get("recursion")),
            skip_if_unchanged=known_size is not None,
            unchanged_size=known_size,
        )
    except Exception as exc:
        return False, header + f"ошибка набора: {type(exc).__name__}: {exc}\n"

    if not res.ok:
                                                                       
                                                          
        tail = (res.log or "").strip().splitlines()
        return False, header + "набор НЕ создан: " + (
            tail[-1][:200] if tail else "причина неизвестна"
        ) + "\n"

    if res.recorded_size is not None:
        work_id = str(work.get("id") or "")
        if work_id:
            try:
                def _mark(c: dict) -> None:
                    update_work(
                        c, work_id,
                        par2_size=int(res.recorded_size),
                        par2_created=_now(),
                    )

                try:
                    update_container(rzp_path, _mark)
                except ContainerLockBusy:
                    pass
            except Exception:
                pass

    if "не изменился" in (res.log or ""):
        return True, header + "архив не изменился, набор остался в силе\n"
    return True, header + f"набор создан, защищает {res.recorded_size} байт\n"


def _write_task_log(rzp_path: str, header: str, log: str,
                    mode: str = "short", rc: int = 0,
                    busy: bool = False, note: str = "") -> None:
    pass




















    if mode == "none":
        return
    try:
        log_path = Path(str(rzp_path) + ".log")
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(header + "\n")
                                                                 
                                                                          
                                                                        
                                                                         
                                                                       
                                          
            if note:
                f.write(note if note.endswith("\n") else note + "\n")
            if mode == "full":
                if log:
                    f.write(log)
            elif mode == "short":
                if rc == 0:
                    f.write("Status: OK\n")
                elif busy:
                    f.write("Status: BUSY (another zpaqfranz is running)\n")
                else:
                    f.write(f"Status: ERROR (rc={rc})\n")
                    if log:
                                                                                
                        clean_log = log.replace("\r", "\n")
                        lines = [ln for ln in clean_log.splitlines() if ln.strip()]
                        tail = "\n".join(lines[-10:])
                        f.write("--- Last output lines ---\n")
                        f.write(tail + "\n")
            f.write("=" * 50 + "\n\n")
    except Exception:
        pass


def _parse_task_args(rest: list) -> tuple:
    pass









    if not rest:
        return "", ""
    rzp_path = str(rest[0]).strip()
    job_id = ""
    i = 1
    while i < len(rest):
        arg = str(rest[i]).strip()
        if arg == "--job" and i + 1 < len(rest):
            job_id = str(rest[i + 1]).strip()
            break
        i += 1
    return rzp_path, job_id


def _has_task_flag(rest: list, flag: str) -> bool:
    pass





    target = str(flag or "").strip().lower()
    if not target:
        return False
    return any(
        str(arg).strip().lower() == target for arg in (rest or [])
    )


def _headless_task(rest: list) -> int:
    pass






































    from core.zpaq_cli import run_zpaq

                             
    rzp_path, job_id = _parse_task_args(rest)
                                                                   
                                                                     
                       
    if_changed = _has_task_flag(rest, "--if-changed")
    if not rzp_path:
        _write_temp_error(
            f"Rizpaq: --task без пути к контейнеру. "
            f"Аргументы: {rest!r}\n"
        )
        return 1
    if not job_id:
                                                                  
                                                                
        _write_temp_error(
            f"Rizpaq: --task без --job. Файл: {rzp_path}. "
            f"Аргументы: {rest!r}\n"
        )
        return 1

                                                                    
                                                                   
                                                    
     
                                                                   
                                                                   
                                       
    try:
        container = load_container(rzp_path)
    except Exception as exc:
        _write_temp_error(
            f"Rizpaq: не удалось прочитать контейнер {rzp_path}: "
            f"{type(exc).__name__}: {exc}\n"
        )
        return 1

                             
    found = find_job(container, job_id)
    if found is None:
        _write_temp_error(
            f"Rizpaq: в контейнере {rzp_path} нет задания с id={job_id!r}. "
            f"Возможно, контейнер отредактировали после регистрации задачи "
            f"в Планировщике, и запись указывает на устаревший id.\n"
        )
        return 1

    work, job = found
    settings = job_to_runnable_settings(work, job)

    action = str(settings.get("action") or "backup").strip().lower()
    retention_stamp = None

    srcs = settings.get("sources") or []
    if action != ACTION_TEST and not srcs:
                                                               
                                                            
        header = _build_log_header(rzp_path, work, job, 1)
        _write_task_log(rzp_path, header, "No sources specified in job.",
                        "full", 1)
        return 1
                                                                  
                                                                 
                                                                 
    if (
        action == ACTION_TEST
        and str(settings.get("test_mode") or "").strip().lower() == TEST_MODE_SYNC
        and not srcs
    ):
        header = _build_log_header(rzp_path, work, job, 1)
        _write_task_log(rzp_path, header, "No sources specified for sync.",
                        "full", 1)
        return 1
    dest = settings.get("dest")
    if not dest:
        header = _build_log_header(rzp_path, work, job, 1)
        _write_task_log(rzp_path, header, "No destination specified in job.",
                        "full", 1)
        return 1

    password = settings.get("password")
    if not password:
        phrase = os.environ.get("RIZPAQ_PHRASE")
        if phrase:
            password = get_password(dest, passphrase=phrase)
    zpaq = _zpaq_bin()
    log_mode = settings.get("task_log_mode") or "short"

    rename_note = ""

                                                                           
                                                                        
                                                         
    from core.archive_naming import has_non_latin as _has_non_latin
    from core.archive_naming import make_latin_name as _make_latin_name

    if _has_non_latin(Path(dest).stem) and "?" not in dest:
        from core.paths import backup_set_exists

                                                                      
                                                                    
                                                                      
        keep_backup = is_backup_set(dest) or backup_set_exists(dest)
        if not keep_backup:
            old_name = Path(dest).name
            dest = _make_latin_name(dest)
                                                                            
                                                                                 
                                    
            rename_note = (
                f"\n[rizpaq] destination renamed for engine compatibility: "
                f"'{old_name}' -> '{Path(dest).name}'\n"
            )

                                                          
     
                                                                       
                                                                    
                                                                 
                                                                     
                          
     
                                                                        
    skip_run = False
    skip_note = ""
    pre_rc = None
    pre_log = ""
    pre_cmd = None
    notify_reason = None
    if if_changed and action == ACTION_BACKUP:
                                                                 
                                                                     
                                                                 
        blocked = _precheck_blocked_reason(settings, dest)
        if blocked:
            skip_note = f"\n[rizpaq] precheck skipped: {blocked}\n"
        elif archive_exists(dest):
            decision, pre_rc, pre_log, pre_cmd = _continuous_precheck(
                zpaq, dest, password, srcs
            )
            if decision == "skip":
                skip_run = True
                skip_note = (
                    "\n[rizpaq] no changes since the last backup, "
                    "backup skipped\n"
                )
            elif decision == "error":
                                                                           
                                                                           
                                      
                 
                                                                      
                                                                           
                                                                             
                                                                          
                                                                       
                                                              
                if not _archive_is_empty(dest):
                    skip_run = True
                    notify_reason = REASON_SYNC_FAILED
                    skip_note = (
                        "\n[rizpaq] sync precheck failed, backup not started\n"
                    )

                                                   
    tmp_dir = None                                              
    cmd = None
    password_target = None                                               
    par2_mode = (action == ACTION_TEST
                 and str(settings.get("test_mode") or "").strip().lower()
                 == "par2")
    restore_mode = (
        action == ACTION_TEST
        and str(settings.get("test_mode") or "").strip().lower() == "restore"
    )
    par2_note = ""
    par2_reason = None                                                
                                                                 
    vss_note = ""
    if settings.get("vss") and vss_ops.longpath_warning(settings):
        vss_note = "[rizpaq] " + vss_ops.longpath_warning(settings) + "\n"

    try:
        if skip_run:
                                                                 
                                                                 
            cmd = pre_cmd
            rc = pre_rc
            log = pre_log
            ok = (pre_rc == 0)
        elif restore_mode:
                                                                          
                                                                        
            from core import restore_drill

                                                                   
                                           
            restore_dest = archive_alias(dest) if is_backup_set(dest) else dest
            cmd = None
            ok, log = restore_drill.run_restore_drill(
                zpaq, restore_dest, password, srcs
            )
            rc = 0 if ok else 1
        elif par2_mode:
                                                                   
                                                                  
                                                                      
                                                             
            cmd = None
            rc, log, par2_state = _headless_par2_verify(dest)
                                                                       
                                                                   
                                                                     
                                
            par2_note = log
                                                                        
                                                                       
                                                                  
                                                                    
                                         
            from core import par2_ops                                                      

            ok = par2_state == par2_ops.STATE_OK
            if not ok:
                par2_reason = PAR2_REASON_BY_STATE.get(par2_state)
        elif action == ACTION_TEST:
            test_mode = settings.get("test_mode") or "full"
            if str(test_mode).strip().lower() == "paranoid":
                                                                  
                                                                   
                                                                       
                                                      
                try:
                    tmp_dir = tempfile.mkdtemp(prefix="rizpaq_task_test_")
                except OSError:
                    tmp_dir = None
            cmd = _build_test_cmd(zpaq, dest, password, test_mode, tmp_dir, srcs,
                                  settings=settings)
        elif action == ACTION_CROP:
                                                                             
                                                                             
            from core import retention as _retention

            policy = str(
                settings.get("retention_policy") or _retention.DEFAULT_POLICY
            )
            from core.zpaq_cli import run_zpaq as _run_zpaq

            prio = settings.get("priority")
            crop_ok, crop_text = _retention.run_apply(
                zpaq, dest, policy, password,
                runner=lambda c, p=prio: _run_zpaq(c, priority=p),
                settings=settings,
            )
            rc = 0 if crop_ok else 1
            log = crop_text
            ok = crop_ok
            cmd = None
        elif action == ACTION_CONSOLIDATE:
                                                                      
                                                                       
                          
            if is_backup_set(dest):
                dest = archive_alias(dest)
            if "?" not in dest:
                rc, log, ok = 1, "concatenate requires a multipart archive\n", False
                cmd = None
            else:
                p = Path(dest)
                                                                   
                                                                   
                if is_backup_set(dest):
                                                                    
                                                                   
                                    
                    base = Path(backup_base(dest))
                    default_out = base.with_name(
                        base.stem + "_merged" + (base.suffix or ".zpaq"))
                else:
                    stem = Path(multipart_base(dest)).stem or "merged"
                    default_out = p.with_name(stem + ".zpaq")
                out = str(settings.get("consolidate_output") or default_out)
                if (is_backup_set(dest)
                        and os.path.normcase(os.path.abspath(out))
                        == os.path.normcase(os.path.abspath(backup_base(dest)))):
                    rc = 1
                    log = ("the output must differ from the backup base name "
                           f"{Path(backup_base(dest)).name}\n")
                    ok = False
                    cmd = None
                else:
                    cmd = [zpaq, "m", dest, out, "-verify"]
                    if Path(out).exists():
                        cmd.append("-force")
                                                                      
                                                                           
                    if password:
                        cmd += ["-key", password]
        elif action == ACTION_SFX:
                                                                    
                                                       
                                                                 
            sfx_dest = str(Path(dest).with_suffix(".exe"))
            cmd = [zpaq, "sfx", dest, sfx_dest]
        elif action == ACTION_INFO:
                                                            
                                                                
            cmd = [zpaq, "i", dest, "-comment"]
        elif action == ACTION_PASSWORD:
                                                           
                                                                                                 
                                                                            
             
                                                                   
                                                                       
                                                                        
                                                                      
                                                                       
                                                                   
            old_pw = password or ""
            new_pw = str(settings.get("new_password") or "").strip()
            if not old_pw or not new_pw:
                                               
                rc, log = 1, "ERROR: password change requires both old and new password\n"
                ok = False
                                                                                      
                cmd = None
            elif "?" in dest:
                                                                             
                rc, log = 1, "ERROR: password change is not supported for multi-volume archives\n"
                ok = False
                cmd = None
            else:
                password_target = password_change.target_for(dest)
                cmd = password_change.build_command(
                    zpaq, dest, password_target, old_pw, new_pw
                )
        elif action == ACTION_CHECKPASSWORD:
                                                                   
                                                 
            cmd = [zpaq, "checkpassword", dest, "-key", password or ""]
        else:
                                                                
                                                                     
                                                     
             
                                                                   
                                                                   
                                                                
                                                                    
                                                                        
                                                                    
                                        
            vss_error = vss_ops.precheck(settings, srcs)
            if vss_error:
                rc, log, ok = 2, vss_note + vss_error + "\n", False
                cmd = None
            else:
                if (settings.get("chunk")
                        and settings.get("create_mode") != CREATE_MODE_BACKUP
                        and "?" not in dest):
                    p = Path(dest)
                    dest = str(p.parent / (p.stem + "_????" + (p.suffix or ".zpaq")))
                cmd = _build_create_cmd(zpaq, settings, srcs, dest, password)

                                                            
         
                                                                         
                                                                         
                                                                        
                                        
        mail_args, deferred_mail, mail_cfg = _mail_plan(
            settings, action, job, dest
        )
        mail_on = False
        if not skip_run and not par2_mode:
            if cmd is not None:
                                                                       
                                                              
                write_lock = nullcontext()
                if action == ACTION_BACKUP and (
                    "?" in str(dest) or is_backup_set(dest)
                ):
                    from core.archive_lock import archive_lock

                    write_lock = archive_lock(dest)
                if mail_args:
                                                                     
                                                   
                    cmd.extend(mail_args)
                    mail_on = True
                try:
                    with write_lock:
                        rc, log = run_zpaq(
                            cmd, priority=settings.get("priority")
                        )
                except ContainerLockBusy:
                    rc, log = 2, "[rizpaq] archive is busy, another job is writing it\n"
                    ok = False
                if vss_note:
                    log = vss_note + log
                                                                      
                                                                     
                                                                    
                                                                        
                                                                      
                                                                       
                            
                 
                                                                      
                                                                        
                                                                       
                                                                
                from core import mail_report as _mail_mod

                rc_eff = _mail_mod.effective_rc(rc, log, mail_on)
                ok = (
                    rc_eff == 0
                    or (rc_eff == 1 and action == ACTION_BACKUP)
                    or (
                        rc_eff == 1
                        and action == ACTION_TEST
                        and is_warning(rc, log or "")
                    )
                ) and not looks_like_busy_error(log or "")
                                                                              
    finally:
        if tmp_dir:
            shutil.rmtree(tmp_dir, ignore_errors=True)

                                                                     
                                                                       
                                                                      
                                                   
    retention_note = ""
    retention_policy = str(settings.get("retention_policy") or "").strip()
    if (
        action == ACTION_BACKUP
        and ok
        and not skip_run
        and retention_policy
        and retention.valid_policy(retention_policy)
        and retention.should_apply(
            job.get("last_retention"), settings.get("retention_every_days")
        )
    ):
        from core.zpaq_cli import run_zpaq as _run_zpaq_ret

        prio_ret = settings.get("priority")
        ret_ok, ret_text = retention.run_apply(
            zpaq, dest, retention_policy, password,
            runner=lambda c, p=prio_ret: _run_zpaq_ret(c, priority=p),
            settings=settings,
        )
        retention_note = "\n[retention]\n" + (ret_text or "") + "\n"
        log = (log or "") + retention_note
        if ret_ok:
            retention_stamp = retention.stamp()
        else:
            ok = False
            rc = 1

    if action == ACTION_PASSWORD and password_target:
        if ok:
            try:
                os.replace(password_target, dest)
            except OSError as exc:
                ok = False
                rc = 1
                log = (log or "") + (
                    "\nERROR: cannot replace the archive with the "
                    f"re-encrypted copy: {exc}\n"
                )
            else:
                password = str(settings.get("new_password") or "").strip()
                settings["password"] = password
        else:
            try:
                os.remove(password_target)
            except OSError:
                pass

                                                     
     
                                                                       
                                                                 
                                                        
     
                                                                     
                                                             
     
                                                                      
                                                                       
                                                                    
                                    
    copy_failed = False
    copy_note = ""
    copy_reason = None
    copy_dir = str(settings.get("copy") or "").strip()
    if action == ACTION_BACKUP and ok and not skip_run and copy_dir:
        copy_ok, copy_text = copy_archive(dest, copy_dir)
        if copy_ok:
            if copy_text:
                copy_note = f"\n[rizpaq] second copy: {copy_text}\n"
        else:
            copy_failed = True
            copy_reason = REASON_COPY_FAILED
            copy_note = (
                f"\n[rizpaq] second copy failed: {copy_text}\n"
            )
                                                                        
                                                                   
                                                                    
                              
            rc = 1

    if rename_note:
        log = rename_note + (log or "")

                                                                    
                                                                      
                                                                    
                                                                          

                                                                      
                                                            
    if ok and password and not skip_run:
        try:
            set_password(dest, password)
        except Exception:
            pass

                                                                   
     
                                                                      
                                                                  
                                                                     
                                                     
    verify_note = ""
    if ok and not skip_run and action == ACTION_BACKUP:
        verify_mode = str(settings.get("verify") or "").strip().lower()
        if verify_mode in ("full", "checksum", "verify", "paranoid"):
            verify_tmp = None
            if verify_mode == "paranoid":
                try:
                    verify_tmp = tempfile.mkdtemp(
                        prefix="rizpaq_task_verify_"
                    )
                except OSError:
                    verify_tmp = None
            try:
                verify_cmd = _build_test_cmd(
                    zpaq, dest, password, verify_mode, verify_tmp, srcs,
                    settings=settings,
                )
                verify_rc, verify_out = run_zpaq(
                    verify_cmd, priority=settings.get("priority")
                )
                verify_note = (
                    f"\n[verify after create] mode={verify_mode} "
                    f"rc={verify_rc}\n{(verify_out or '').strip()[-4000:]}\n"
                )
                log = (log or "") + verify_note
            finally:
                if verify_tmp:
                    shutil.rmtree(verify_tmp, ignore_errors=True)

                                                                     
                                                        
     
                                                                        
                                                                          
                                                                        
                                                                      
                                                                         
                                                                           
     
                                                                        
                                                                           
     
                                                                        
                                                                      
                                                         
    par2_skipped = False
    if (ok and not skip_run
            and action in (ACTION_BACKUP, ACTION_CROP, ACTION_PASSWORD)
            and settings.get("par2_enabled")):
                                                                   
                                                                        
                                            
        par2_ok, par2_note = _headless_par2(
            rzp_path, work, job, dest, settings
        )
        if not par2_ok:
            par2_reason = REASON_PAR2_FAILED
    else:
        par2_ok = True

                                                           
     
                                                                 
                                                                    
                                                                      
                                                                   
                                                                      
                                                                   
                                                                
                                                                     
                                                  
    if ok and not skip_run and action != ACTION_TEST:
        try:
            from core import index_refresh
            index_refresh.refresh_index_sync(zpaq, dest, password)
        except Exception:
            pass

                                                                       
    extra_ok = True
    extra_note = ""
    if (
        ok and not skip_run and action == ACTION_BACKUP
        and settings.get("extra_dests")
    ):
        try:
            from core import extra_dests

            dests = extra_dests.prepare_dests(
                dest, settings.get("extra_dests")
            )
            if dests:
                extra_ok, extra_log = extra_dests.run_extra_dests(
                    zpaq, settings, srcs, dests, password,
                    build_cmd=_build_create_cmd,
                    runner=run_zpaq,
                    work=work,
                    rzp_path=rzp_path,
                )
                extra_note = extra_log
                log = (log or "") + extra_log
        except Exception as exc:
            extra_ok = False
            extra_note = "\n[extra archives] FAIL: %s: %s" % (
                type(exc).__name__, exc
            )
            log = (log or "") + extra_note

                                                         
     
                                                                   
                                                                    
                                                                         
                                                                           
                                                                
                                                           
    mail_note = ""
    if deferred_mail and action == ACTION_BACKUP and not skip_run:
        mail_note = _send_deferred_mail(
            zpaq, mail_cfg, job, dest, rc, ok, log or "",
            copy_note or "", par2_note or "",
        )

                                                              
     
                                                                   
                                                                     
                                                                   
                                                                 
                                                                     
                                                        
    busy = (
        (not ok) and (not skip_run) and looks_like_busy_error(log or "")
    )
    if ok and not copy_failed and par2_ok and extra_ok:
        status = "ok"
    elif busy:
        status = "busy"
    else:
        status = "error"

                                                                    
                                                                       
                                                                  
                                                                    
                                                                    
                                              
    if status != "ok" and rc == 0:
        rc = 1

                                                                
                                                                   
                                                                
                                         
    try:
        def _mutate(c: dict) -> None:
            update_job_meta(
                c, job_id, status,
                reason=(notify_reason or par2_reason or copy_reason),
            )
            if retention_stamp:
                found_job = find_job(c, job_id)
                if found_job is not None:
                    found_job[1]["last_retention"] = retention_stamp

        try:
            update_container(rzp_path, _mutate)
        except ContainerLockBusy:
            pass
    except Exception:
        pass

                                                   
    log_header = _build_log_header(rzp_path, work, job, rc,
                                   password, cmd=cmd)
    task_note = (skip_note + (copy_note or "") + verify_note
                 + (par2_note or "") + extra_note + mail_note
                 + retention_note)
    _write_task_log(rzp_path, log_header, log, log_mode, rc, busy=busy,
                    note=task_note)
    if log:
        write_archive_log(dest, log, settings, password)

                                                                
                                                             
    if not ok and not busy:
        try:
            temp_log = Path(tempfile.gettempdir()) / "rizpaq_task_error.log"
            with open(temp_log, "a", encoding="utf-8") as f:
                f.write(log_header + "\n" + (log or "") + "\n\n")
        except Exception:
            pass

                                                              
                                                                  
                                                                 
                                                                    
             
    if not (skip_run and ok):
        _notify_task_result(work, job, status,
                            (notify_reason or par2_reason or copy_reason),
                            dest)

                                                                        
                                                                      
                                                                     
                               
    try:
        from core import heartbeat as _heartbeat

        _heartbeat.send_if_needed(
            zpaq, None, os.path.dirname(str(rzp_path or ""))
        )
    except Exception:
        pass

    return 0 if (ok and not copy_failed and par2_ok and extra_ok) else 1


def _mail_plan(settings: dict, action: str, job: dict, dest: str) -> tuple:
    pass
















    try:
        from core import config as config_mod
        from core import mail_report

        mail = mail_report.from_settings(config_mod.load())
    except Exception:
        return [], "", None
    if not mail.ready():
        return [], "", None
    if action not in (ACTION_BACKUP, ACTION_TEST):
        return [], "", None
    title = str(
        (job or {}).get("title")
        or (job or {}).get("name")
        or Path(str(dest or "")).stem
        or ""
    ).strip()
    if action == ACTION_BACKUP and settings.get("par2_enabled"):
        return [], title, mail
    return mail_report.report_args(mail, title), "", mail


def _send_deferred_mail(zpaq: str, mail, job: dict, dest: str, rc: int,
                        ok: bool, log: str, copy_note: str = "",
                        par2_note: str = "") -> str:
    pass










    try:
        from core import mail_report

        customer = str(
            (job or {}).get("title")
            or (job or {}).get("name")
            or Path(str(dest or "")).stem
            or ""
        ).strip()
        subject = mail_report.subject_for(customer, ok, warnings=(rc == 1))
        parts = [
            "Archive: %s" % dest,
            "Return code: %s" % rc,
            "",
            str(log or ""),
        ]
        if copy_note:
            parts.append(str(copy_note))
        if par2_note:
            parts.append(str(par2_note))
        rc_mail, out = mail_report.send_log_email(
            zpaq, mail, subject, "\n".join(parts), customer
        )
        if rc_mail == 0 and not mail_report.mail_not_sent(out):
            return "\n[rizpaq] email report sent\n"
        last = ""
        for line in str(out or "").strip().splitlines():
            if line.strip():
                last = line.strip()
        return "\n[rizpaq] email report NOT sent: %s\n" % (last or rc_mail)
    except Exception as exc:
        return "\n[rizpaq] email report failed: %s: %s\n" % (
            type(exc).__name__, exc
        )


def _notify_task_result(work: dict, job: dict, status: str,
                        reason, archive: str) -> None:
    pass







    try:
        from core import config as config_mod
        from core import notify as notify_mod

        notify_mod.notify_job(
            config_mod.load(),
            work,
            job,
            status,
            reason=str(reason or ""),
            archive=str(archive or ""),
        )
    except Exception:
        pass


def _build_log_header(rzp_path: str, work: dict, job: dict,
                      rc: int, password=None, cmd=None) -> str:
    pass













    from core.tasks import job_to_runnable_settings                                
    from core.zpaq_cli import safe_cmdline

    lines = [
        f"--- Rizpaq task run {datetime.now()} ---",
        f"Task file: {rzp_path}",
        f"Work id:   {work.get('id','')}",
        f"Work:      {work.get('title','')}",
        f"Job id:    {job.get('id','')}",
        f"Job:       {job.get('title','')}",
        f"Action:    {job.get('action','backup')}",
    ]
    if cmd:
        try:
            lines.append(f"Command:   {safe_cmdline(cmd, password)}")
        except Exception:
            pass
    else:
                                                                      
                                                                
                                                                 
        try:
            _ = job_to_runnable_settings(work, job)                       
        except Exception:
            pass
    lines.append(f"Return code: {rc}")
    return "\n".join(lines)