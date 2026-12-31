// Старое хранилище паролей archive_passwords.json.
//
// Раньше Rizpaq держал пароли архивов здесь (base64 по нормализованному пути).
// Сейчас пароли живут в secrets.dat (DPAPI, см. crate::secrets), но файл
// до сих пор читается: Python-часть смотрит сюда вторым шагом
// (core/password_store.py::get_password), и собранный EXE должен вести себя
// так же, иначе задание, сохранённое до перехода, останется без ключа.
//
// Запись сюда больше не ведётся: и GUI, и раннер пишут в secrets.dat.

use base64::Engine as _;
use serde_json::Value;
use std::path::{Path, PathBuf};

pub const STORE_NAME: &str = "archive_passwords.json";

fn store_dir() -> Option<PathBuf> {
    crate::cfg::config_path()?.parent().map(|d| d.to_path_buf())
}

// Аналог core/archive_id.py::legacy_key: normcase + abspath.
pub(crate) fn norm_key(archive_path: &str) -> String {
    let s = archive_path.replace('/', "\\").to_lowercase();
    let is_abs = s.starts_with('\\')
        || (s.len() >= 2 && s.as_bytes()[1] == b':');
    let s = if is_abs {
        s
    } else {
        let cwd = std::env::current_dir()
            .map(|c| c.to_string_lossy().replace('/', "\\").to_lowercase())
            .unwrap_or_default();
        if cwd.ends_with('\\') {
            format!("{}{}", cwd, s)
        } else {
            format!("{}\\{}", cwd, s)
        }
    };
    normpath(&s)
}

fn normpath(s: &str) -> String {
    let (prefix, rest, rooted): (String, &str, bool) = if s.len() >= 2 && s.as_bytes()[1] == b':' {
        (s[..2].to_string(), &s[2..], true)
    } else if s.starts_with("\\\\") {
        let after = &s[2..];
        match after.find('\\') {
            Some(p1) => match after[p1 + 1..].find('\\') {
                Some(p2) => (
                    s[..2 + p1 + 1 + p2].to_string(),
                    &after[p1 + 1 + p2..],
                    true,
                ),
                None => (s.to_string(), "", true),
            },
            None => (s.to_string(), "", true),
        }
    } else {
        (String::new(), &s[..], s.starts_with('\\'))
    };

    let mut comps: Vec<&str> = Vec::new();
    for part in rest.split('\\') {
        if part.is_empty() || part == "." {
            continue;
        }
        if part == ".." {
            match comps.last() {
                Some(&"..") => comps.push(".."),
                Some(_) => {
                    comps.pop();
                }
                None => {
                    if !rooted {
                        comps.push("..");
                    }
                }
            }
            continue;
        }
        comps.push(part);
    }

    if prefix.is_empty() {
        if comps.is_empty() {
            return if rooted { "\\".to_string() } else { ".".to_string() };
        }
        if rooted {
            return format!("\\{}", comps.join("\\"));
        }
        return comps.join("\\");
    }
    if prefix.ends_with(':') {
        format!("{}\\{}", prefix, comps.join("\\"))
    } else if comps.is_empty() {
        prefix
    } else {
        format!("{}\\{}", prefix, comps.join("\\"))
    }
}

fn report(message: &str) {
    crate::cfg::write_error_log_named(message, "password_store.log");
}

pub fn legacy_password(archive_path: &str) -> Option<String> {
    let dir = store_dir()?;
    legacy_password_at(&dir, archive_path)
}

// Тот же поиск, но в заданном каталоге настроек — для тестов и проверок,
// чтобы не зависеть от ZPAQ_GUI_CONFIG (глобальная переменная процесса).
pub fn legacy_password_at(store_dir: &Path, archive_path: &str) -> Option<String> {
    let path = store_dir.join(STORE_NAME);
    let text = std::fs::read_to_string(&path).ok()?;
    if text.trim().is_empty() {
        return None;
    }
    let data: Value = match serde_json::from_str(&text) {
        Ok(value) => value,
        Err(e) => {
            report(&format!(
                "файл паролей повреждён и не будет прочитан: {} ({})",
                path.display(),
                e
            ));
            return None;
        }
    };
    let encoded = data.get(norm_key(archive_path).as_str())?.as_str()?;
    if encoded.is_empty() {
        return None;
    }
    let bytes = base64::engine::general_purpose::STANDARD
        .decode(encoded)
        .ok()?;
    let password = String::from_utf8(bytes).ok()?;
    if password.is_empty() {
        None
    } else {
        Some(password)
    }
}
