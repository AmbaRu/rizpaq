
use rizpaq_task::{tasks, vss};
use serde_json::json;
use std::path::{Path, PathBuf};
use std::process::{Command, ExitStatus};

fn stub_engine(root: &Path) -> PathBuf {
    let stub = root.join("stub_engine.cmd");
    std::fs::write(
        &stub,
        "@echo off\r\n\
         > \"%~dp0engine_ran.txt\" echo ran\r\n\
         > \"%~dp0engine_args.txt\" echo %*\r\n\
         exit /b 0\r\n",
    )
    .unwrap();
    stub
}

struct Run {
    root: PathBuf,
    marker: PathBuf,
    args_path: PathBuf,
    log_path: PathBuf,
    container_path: PathBuf,
    outcome: ExitStatus,
}

impl Run {
    fn new(name: &str, sources: &[String], vss_on: bool) -> Run {
        Run::new_with_longpath(name, sources, vss_on, false)
    }

    fn new_with_longpath(
        name: &str,
        sources: &[String],
        vss_on: bool,
        longpath: bool,
    ) -> Run {
        let root = std::env::temp_dir().join(format!(
            "rizpaq_vss_{}_{}",
            name,
            std::process::id()
        ));
        let _ = std::fs::remove_dir_all(&root);
        std::fs::create_dir_all(&root).unwrap();

        let zpaq = stub_engine(&root);
        let archive = root.join("a.zpaq");
        let container_path = root.join("job.rzp");
        let config_path = root.join("zpaq_gui.json");

        let mut job = json!({
            "id": "j1",
            "title": "Job",
            "action": "backup",
            "copy": "",
            "par2_enabled": false,
        });
        if vss_on {
            job["vss"] = json!(true);
        }
        if longpath {
            job["longpath"] = json!(true);
        }
        let container = json!({
            "format": "rizpaq.tasks",
            "version": 1,
            "works": [{
                "id": "w1",
                "title": "Work",
                "sources": sources,
                "dest": archive.to_string_lossy(),
                "jobs": [job],
            }],
        });
        std::fs::write(
            &container_path,
            serde_json::to_string_pretty(&container).unwrap(),
        )
        .unwrap();
        std::fs::write(&config_path, json!({"language": "en"}).to_string()).unwrap();

        let outcome = Command::new(env!("CARGO_BIN_EXE_rizpaq_task"))
            .arg("--task")
            .arg(&container_path)
            .arg("--job")
            .arg("j1")
            .env("ZPAQ_GUI_CONFIG", &config_path)
            .env("ZPAQ_BIN", &zpaq)
            .status()
            .expect("запустить headless-раннер");

        Run {
            marker: root.join("engine_ran.txt"),
            args_path: root.join("engine_args.txt"),
            log_path: PathBuf::from(format!(
                "{}.log",
                container_path.to_string_lossy()
            )),
            root,
            container_path,
            outcome,
        }
    }

    fn status(&self) -> String {
        let saved = tasks::load_container(&self.container_path);
        saved["works"][0]["jobs"][0]["last_status"]
            .as_str()
            .unwrap_or("")
            .to_string()
    }

    fn log(&self) -> String {
        std::fs::read_to_string(&self.log_path).unwrap_or_default()
    }

    fn cleanup(self) {
        let _ = std::fs::remove_dir_all(&self.root);
    }
}

fn temp_source(name: &str, text: &str) -> PathBuf {
    let source = std::env::temp_dir().join(format!(
        "rizpaq_vss_{}_src_{}",
        name,
        std::process::id()
    ));
    let _ = std::fs::remove_dir_all(&source);
    std::fs::create_dir_all(&source).unwrap();
    std::fs::write(source.join("data.txt"), text).unwrap();
    source
}

#[test]
fn non_local_source_is_refused_before_engine() {
    let run = Run::new("mask", &["*".to_string()], true);
    let status = run.status();
    let log = run.log();
    let marker = run.marker.exists();
    run.cleanup();

    assert_eq!(status, "error", "статус задания должен быть error");
    assert!(!marker, "движок не должен запускаться при плохом VSS");
    assert!(
        log.to_lowercase().contains("local path"),
        "в логе должна быть понятная причина, а не VSS need X:something:\n{}",
        log
    );
}

#[test]
fn missing_admin_rights_are_refused_before_engine() {
    if vss::is_admin() {
        eprintln!("skip: тест запущен с правами администратора");
        return;
    }
    let source = temp_source("admin", "vss\n");
    let run = Run::new("admin", &[source.to_string_lossy().into_owned()], true);
    let status = run.status();
    let log = run.log();
    let marker = run.marker.exists();
    run.cleanup();
    let _ = std::fs::remove_dir_all(&source);

    assert_eq!(status, "error", "статус задания должен быть error");
    assert!(!marker, "движок не должен запускаться без прав администратора");
    assert!(
        log.to_lowercase().contains("administrator"),
        "в логе должно быть требование прав администратора:\n{}",
        log
    );
}

#[test]
fn longpath_with_vss_runs_without_the_flag_and_warns() {
    let elevated = vss::is_admin();
    let source = temp_source("longpath", "vss + longpath\n");
    let run = Run::new_with_longpath(
        "longpath",
        &[source.to_string_lossy().into_owned()],
        true,
        true,
    );
    let status = run.status();
    let log = run.log();
    let marker = run.marker.exists();
    let args = std::fs::read_to_string(&run.args_path).unwrap_or_default();
    run.cleanup();
    let _ = std::fs::remove_dir_all(&source);

    if elevated {
        assert_eq!(status, "ok", "задание с VSS+longpath должно выполниться");
        assert!(marker, "движок должен запускаться, longpath больше не блокер");
        assert!(
            !args.contains("-longpath"),
            "в команду не должен уйти -longpath:\n{}",
            args
        );
    } else {
        assert_eq!(status, "error", "без прав VSS всё ещё блокируется");
        assert!(!marker, "движок не должен запускаться без прав администратора");
    }
    assert!(
        log.to_lowercase().contains("long path"),
        "в логе должно быть предупреждение про long path:\n{}",
        log
    );
}

#[test]
fn vss_off_still_runs_the_engine() {
    let source = temp_source("off", "vss off\n");
    let run = Run::new("off", &[source.to_string_lossy().into_owned()], false);
    let status = run.status();
    let marker = run.marker.exists();
    let outcome = run.outcome.success();
    run.cleanup();
    let _ = std::fs::remove_dir_all(&source);

    assert!(outcome, "обычное задание должно завершиться успешно");
    assert!(marker, "без VSS движок обязан запускаться");
    assert_eq!(status, "ok", "обычный бэкап должен быть успешным");
}
