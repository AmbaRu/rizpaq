
use std::fs::OpenOptions;
use std::io::Write;
use std::path::{Path, PathBuf};
use serde_json::Value;

const PASSWORD_VALUE_FLAGS: &[&str] = &["-key"];
const PASSWORD_INLINE_PREFIX: &str = "-p";
const MASK: &str = "***";
pub const DEFAULT_ARCHIVE_LOG_MAX_BYTES: u64 = 10 * 1024 * 1024;
const LOG_TIME_FMT: &str = "%Y-%m-%d %H:%M:%S";
const LOG_FLAGS: &[&str] = &[
    "-key", "-key2", "-franzen", "-franzen2", "-mailpassword", "-password",
];

fn mask_log_line(line: &str, password: Option<&str>) -> String {
    let chars: Vec<char> = line.chars().collect();
    let mut tokens: Vec<(usize, usize)> = Vec::new();
    let mut i = 0;
    while i < chars.len() {
        if chars[i].is_whitespace() {
            i += 1;
            continue;
        }
        let start = i;
        while i < chars.len() && !chars[i].is_whitespace() {
            i += 1;
        }
        tokens.push((start, i));
    }
    let mut ranges: Vec<(usize, usize)> = Vec::new();
    for (idx, (s, e)) in tokens.iter().enumerate() {
        let token: String = chars[*s..*e].iter().collect();
        if LOG_FLAGS.contains(&token.as_str()) {
            if let Some((ns, ne)) = tokens.get(idx + 1) {
                ranges.push((*ns, *ne));
            }
            continue;
        }
        if let Some(pw) = password {
            if pw.is_empty() {
                continue;
            }
            if token == pw {
                ranges.push((*s, *e));
            } else if token.starts_with(PASSWORD_INLINE_PREFIX)
                && &token[PASSWORD_INLINE_PREFIX.len()..] == pw
            {
                ranges.push((*s + PASSWORD_INLINE_PREFIX.len(), *e));
            }
        }
    }
    if ranges.is_empty() {
        return line.to_string();
    }
    ranges.sort();
    let mut out = String::new();
    let mut last = 0;
    for (s, e) in ranges {
        if s < last {
            continue;
        }
        out.extend(chars[last..s].iter());
        out.push_str(MASK);
        last = e;
    }
    out.extend(chars[last..].iter());
    out
}

pub fn archive_log_path(archive: &str) -> Option<PathBuf> {
    let text = archive.trim();
    if text.is_empty() || text.contains('?') {
        return None;
    }
    let p = Path::new(text);
    Some(p.with_extension("log"))
}

fn bound_archive_log(path: &Path, max_bytes: u64) {
    if max_bytes == 0 {
        return;
    }
    let size = match std::fs::metadata(path) {
        Ok(m) => m.len(),
        Err(_) => return,
    };
    if size <= max_bytes {
        return;
    }
    let data = match std::fs::read(path) {
        Ok(d) => d,
        Err(_) => return,
    };
    let start = data.len().saturating_sub(max_bytes as usize);
    let mut tail = &data[start..];
    if start > 0 {
        if let Some(nl) = tail.iter().position(|b| *b == b'\n') {
            tail = &tail[nl + 1..];
        }
    }
    let tmp = path.with_extension("log.tmp");
    if std::fs::write(&tmp, tail).is_ok() {
        let _ = std::fs::rename(&tmp, path);
    }
}

pub fn write_archive_log(
    dest: &str,
    output: &str,
    settings: &Value,
    password: Option<&str>,
) -> Option<PathBuf> {
    let mode = settings
        .get("task_log_mode")
        .and_then(Value::as_str)
        .unwrap_or("")
        .trim()
        .to_lowercase();
    if mode != "full" {
        return None;
    }
    if output.is_empty() {
        return None;
    }
    let path = archive_log_path(dest)?;
    let stamp = chrono::Local::now().format(LOG_TIME_FMT).to_string();
    let mut buf = String::new();
    for raw in output.replace('\r', "\n").lines() {
        buf.push('[');
        buf.push_str(&stamp);
        buf.push_str("] ");
        buf.push_str(&mask_log_line(raw, password));
        buf.push('\n');
    }
    if buf.is_empty() {
        return None;
    }
    let mut file = OpenOptions::new().create(true).append(true).open(&path).ok()?;
    file.write_all(buf.as_bytes()).ok()?;
    bound_archive_log(&path, DEFAULT_ARCHIVE_LOG_MAX_BYTES);
    Some(path)
}

pub fn mask_secrets(cmd: &[String], password: Option<&str>) -> Vec<String> {
    let pw = match password {
        Some(p) if !p.is_empty() => p,
        _ => return cmd.to_vec(),
    };
    let mut masked: Vec<String> = Vec::with_capacity(cmd.len());
    let mut expect_value = false;
    for arg in cmd {
        if expect_value {
            masked.push(MASK.to_string());
            expect_value = false;
            continue;
        }
        if PASSWORD_VALUE_FLAGS.contains(&arg.as_str()) {
            masked.push(arg.clone());
            expect_value = true;
            continue;
        }
        if let Some(tail) = arg.strip_prefix(PASSWORD_INLINE_PREFIX) {
            if tail == pw {
                masked.push(format!("{}{}", PASSWORD_INLINE_PREFIX, MASK));
                continue;
            }
        }
        if arg == pw {
            masked.push(MASK.to_string());
        } else {
            masked.push(arg.clone());
        }
    }
    masked
}

pub fn list2cmdline(args: &[String]) -> String {
    let mut out = String::new();
    for arg in args {
        if !out.is_empty() {
            out.push(' ');
        }
        let needquote = arg.is_empty() || arg.contains(' ') || arg.contains('\t');
        let mut bs = 0usize;
        if needquote {
            out.push('"');
        }
        for c in arg.chars() {
            if c == '\\' {
                bs += 1;
            } else if c == '"' {
                for _ in 0..bs * 2 {
                    out.push('\\');
                }
                bs = 0;
                out.push_str("\\\"");
            } else {
                for _ in 0..bs {
                    out.push('\\');
                }
                bs = 0;
                out.push(c);
            }
        }
        if needquote {
            for _ in 0..bs * 2 {
                out.push('\\');
            }
            out.push('"');
        } else {
            for _ in 0..bs {
                out.push('\\');
            }
        }
    }
    out
}

pub fn safe_cmdline(cmd: &[String], password: Option<&str>) -> String {
    list2cmdline(&mask_secrets(cmd, password))
}

fn vstr(v: Option<&Value>) -> String {
    v.and_then(Value::as_str).unwrap_or("").to_string()
}

pub fn build_log_header(
    rzp_path: &str,
    work: &Value,
    job: &Value,
    rc: i32,
    password: Option<&str>,
    cmd: Option<&[String]>,
) -> String {
    let mut lines: Vec<String> = Vec::new();
    lines.push(format!(
        "--- Rizpaq task run {} ---",
        chrono::Local::now().format("%Y-%m-%d %H:%M:%S%.6f")
    ));
    lines.push(format!("Task file: {}", rzp_path));
    lines.push(format!("Work id:   {}", vstr(work.get("id"))));
    lines.push(format!("Work:      {}", vstr(work.get("title"))));
    lines.push(format!("Job id:    {}", vstr(job.get("id"))));
    lines.push(format!("Job:       {}", vstr(job.get("title"))));
    lines.push(format!(
        "Action:    {}",
        job.get("action").and_then(Value::as_str).unwrap_or("backup")
    ));
    if let Some(c) = cmd {
        lines.push(format!("Command:   {}", safe_cmdline(c, password)));
    }
    lines.push(format!("Return code: {}", rc));
    lines.join("\n")
}

pub fn write_task_log(
    rzp_path: &str,
    header: &str,
    log: &str,
    mode: &str,
    rc: i32,
    busy: bool,
    note: &str,
) {
    if mode == "none" {
        return;
    }
    let path = format!("{}.log", rzp_path);
    let mut buf = String::new();
    buf.push_str(header);
    buf.push('\n');
    if !note.is_empty() {
        buf.push_str(note);
        if !note.ends_with('\n') {
            buf.push('\n');
        }
    }
    if mode == "full" {
        if !log.is_empty() {
            buf.push_str(log);
        }
    } else if mode == "short" {
        if rc == 0 {
            buf.push_str("Status: OK\n");
        } else if busy {
            buf.push_str("Status: BUSY (another zpaqfranz is running)\n");
        } else {
            buf.push_str(&format!("Status: ERROR (rc={})\n", rc));
            if !log.is_empty() {
                let clean = log.replace('\r', "\n");
                let lines: Vec<&str> = clean
                    .split('\n')
                    .filter(|l| !l.trim().is_empty())
                    .collect();
                let start = lines.len().saturating_sub(10);
                buf.push_str("--- Last output lines ---\n");
                buf.push_str(&lines[start..].join("\n"));
                buf.push('\n');
            }
        }
    }
    buf.push_str(&"=".repeat(50));
    buf.push_str("\n\n");
    if let Ok(mut f) = OpenOptions::new().create(true).append(true).open(&path) {
        let _ = f.write_all(buf.as_bytes());
    }
}

pub fn final_rc(status: &str, rc: i32) -> i32 {
    if status != "ok" && rc == 0 {
        1
    } else {
        rc
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn failure_after_engine_raises_zero_rc() {
        assert_eq!(final_rc("error", 0), 1);
        assert_eq!(final_rc("busy", 0), 1);
    }

    #[test]
    fn success_and_real_engine_codes_are_untouched() {
        assert_eq!(final_rc("ok", 0), 0);
        assert_eq!(final_rc("ok", 1), 1);
        assert_eq!(final_rc("error", 2), 2);
    }
}
