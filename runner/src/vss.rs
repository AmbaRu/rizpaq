
pub const NO_SOURCES: &str = "no_sources";
pub const NOT_LOCAL: &str = "not_local";
pub const UNC: &str = "unc";
pub const MULTIPLE_DRIVES: &str = "multiple_drives";
pub const LONGPATH_CONFLICT: &str = "longpath_conflict";

pub const ADMIN_TEXT: &str = "VSS requires administrator rights, but this run is not elevated. Start Rizpaq as administrator (for a scheduled job, register the task with 'Run with highest privileges') or disable VSS.";

pub const LONGPATH_TEXT: &str = "VSS and long path support cannot be used together in this zpaqfranz version: -longpath rewrites sources to //?/C:\\..., which VSS rejects with 'VSS need X:something as path (missing :)'. Turn off 'Long path support (>255)' or VSS and run the job again.";

pub fn settings_conflict(vss: bool, longpath: bool) -> bool {
    vss && longpath
}

pub fn source_problem(srcs: &[String]) -> Option<(&'static str, String)> {
    let mut first_drive: Option<char> = None;
    let mut seen_any = false;
    for raw in srcs {
        let text = raw.trim();
        if text.is_empty() {
            continue;
        }
        seen_any = true;
        if text.starts_with("\\\\") || text.starts_with("//") {
            return Some((UNC, text.to_string()));
        }
        let bytes = text.as_bytes();
        if bytes.len() < 2 || bytes[1] != b':' || !bytes[0].is_ascii_alphabetic() {
            return Some((NOT_LOCAL, text.to_string()));
        }
        let drive = (bytes[0] as char).to_ascii_uppercase();
        match first_drive {
            None => first_drive = Some(drive),
            Some(prev) if prev != drive => {
                return Some((MULTIPLE_DRIVES, text.to_string()));
            }
            _ => {}
        }
    }
    if !seen_any || first_drive.is_none() {
        return Some((NO_SOURCES, String::new()));
    }
    None
}

pub fn problem_text(code: &str, bad: &str) -> String {
    match code {
        UNC => format!(
            "VSS cannot use the network path {}: it needs a local path \
             with a drive letter. Use a local disk or disable VSS.",
            bad
        ),
        MULTIPLE_DRIVES => format!(
            "VSS can back up only one drive per run, but the sources are \
             on different drives ({}). Split the job or disable VSS.",
            bad
        ),
        NO_SOURCES => "VSS needs at least one local source path.".to_string(),
        LONGPATH_CONFLICT => LONGPATH_TEXT.to_string(),
        _ => format!(
            "VSS needs local paths with a drive letter (for example \
             C:\\Users\\...), got {}. Use a local disk or disable VSS.",
            bad
        ),
    }
}

pub fn precheck(srcs: &[String], longpath: bool) -> Option<String> {
    if settings_conflict(true, longpath) {
        return Some(LONGPATH_TEXT.to_string());
    }
    if let Some((code, bad)) = source_problem(srcs) {
        return Some(problem_text(code, &bad));
    }
    if !is_admin() {
        return Some(ADMIN_TEXT.to_string());
    }
    None
}

#[cfg(windows)]
pub fn is_admin() -> bool {
    #[link(name = "shell32")]
    extern "system" {
        fn IsUserAnAdmin() -> i32;
    }
    unsafe { IsUserAnAdmin() != 0 }
}

#[cfg(not(windows))]
pub fn is_admin() -> bool {
    false
}
