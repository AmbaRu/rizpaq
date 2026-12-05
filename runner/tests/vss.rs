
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
fn longpath_warning_when_vss_on() {
    let text = vss::longpath_warning(true, true).unwrap();
    assert!(text.to_lowercase().contains("long path"));
    assert!(vss::longpath_warning(false, true).is_none());
    assert!(vss::longpath_warning(true, false).is_none());
}

#[test]
fn cmdline_drops_longpath_when_vss_on() {
    let mut settings = serde_json::json!({
        "vss": true,
        "longpath": true,
    });
    let cmd = rizpaq_task::cmdline::build_create_cmd(
        "zpaq",
        &settings,
        &srcs(&[r"C:\data"]),
        r"C:\a.zpaq",
        None,
    );
    assert!(cmd.iter().any(|a| a == "-vss"));
    assert!(!cmd.iter().any(|a| a == "-longpath"));

    settings["vss"] = serde_json::json!(false);
    let cmd = rizpaq_task::cmdline::build_create_cmd(
        "zpaq",
        &settings,
        &srcs(&[r"C:\data"]),
        r"C:\a.zpaq",
        None,
    );
    assert!(cmd.iter().any(|a| a == "-longpath"));
}
