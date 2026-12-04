
use rizpaq_task::vss;

fn srcs(items: &[&str]) -> Vec<String> {
    items.iter().map(|s| s.to_string()).collect()
}

#[test]
fn local_sources_on_one_drive_are_ok() {
    assert!(vss::source_problem(&srcs(&[r"D:\data", r"D:\photos\*"])).is_none());
}

#[test]
fn relative_mask_is_rejected() {
    let (code, bad) = vss::source_problem(&srcs(&["*"])).unwrap();
    assert_eq!(code, vss::NOT_LOCAL);
    assert_eq!(bad, "*");
}

#[test]
fn unc_path_is_rejected() {
    let (code, bad) = vss::source_problem(&srcs(&[r"\\server\share\data"])).unwrap();
    assert_eq!(code, vss::UNC);
    assert_eq!(bad, r"\\server\share\data");
}

#[test]
fn multiple_drives_are_rejected() {
    let (code, bad) = vss::source_problem(&srcs(&[r"D:\data", r"E:\photos"])).unwrap();
    assert_eq!(code, vss::MULTIPLE_DRIVES);
    assert_eq!(bad, r"E:\photos");
}

#[test]
fn empty_sources_are_rejected() {
    let (code, _) = vss::source_problem(&[]).unwrap();
    assert_eq!(code, vss::NO_SOURCES);
}

#[test]
fn problem_text_mentions_local_path() {
    let text = vss::problem_text(vss::UNC, r"\\server\share");
    assert!(text.to_lowercase().contains("local path"));
    assert!(text.contains(r"\\server\share"));
}

#[test]
fn longpath_conflict_is_reported_before_admin() {
    let text = vss::precheck(&srcs(&[r"C:\data"]), true).unwrap();
    assert!(text.to_lowercase().contains("long path"));
    assert!(!text.to_lowercase().contains("administrator"));
}

#[test]
fn longpath_is_ok_without_vss_conflict() {
    assert!(!vss::settings_conflict(false, true));
    assert!(vss::settings_conflict(true, true));
    assert!(!vss::settings_conflict(true, false));
}
