"""Команда смены пароля архива с учётом версии движка.

До 66.5:  zpaqfranz password <источник> <результат> -key old -key2 new
С 66.5:   zpaqfranz password <источник> -to <результат> -key old -key2 new
(старая форма отклоняется кодом 46707, ничего не записав).
"""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from core import engine_version as _ev

# С этой версии `password` понимает только форму с -to.
PASSWORD_TO_SINCE = (66, 5)


def uses_to_syntax(zpaq_bin: str, version: Optional[_ev.Version] = None) -> bool:
    if version is None:
        version = _ev.engine_version(zpaq_bin)
    return _ev.at_least(version, *PASSWORD_TO_SINCE)


def target_for(source: str) -> str:
    """Путь результата перешифровки: рядом с исходником, с именем .new."""
    p = Path(str(source))
    return str(p.with_name(p.stem + ".new" + (p.suffix or ".zpaq")))


def build_command(
    zpaq_bin: str,
    source: str,
    target: str,
    old_password: str,
    new_password: str,
    to_syntax: Optional[bool] = None,
) -> list:
    if to_syntax is None:
        to_syntax = uses_to_syntax(zpaq_bin)
    cmd = [str(zpaq_bin), "password", str(source)]
    if to_syntax:
        cmd += ["-to", str(target)]
    else:
        cmd.append(str(target))
    cmd += ["-key", str(old_password), "-key2", str(new_password), "-force"]
    return cmd
