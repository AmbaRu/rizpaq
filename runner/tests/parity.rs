
use rizpaq_task::{cmdline, log, naming, tasks};
use serde_json::Value;
use std::path::PathBuf;

fn fixtures_dir() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("tests")
        .join("fixtures")
}

// job_to_runnable_settings читает пароль из secrets.dat / archive_passwords.json.
// Чтобы результат не зависел от машины разработчика, подменяем каталог настроек
// пустым временным: cfg::config_path() смотрит ZPAQ_GUI_CONFIG первым.
fn isolate_config(tag: &str) -> PathBuf {
    let dir = std::env::temp_dir().join(format!(
        "rizpaq_parity_{}_{}",
        tag,
        std::process::id()
    ));
    let _ = std::fs::remove_dir_all(&dir);
    std::fs::create_dir_all(&dir).expect("создать временный каталог настроек");
    let path = dir.join("zpaq_gui.json");
    std::env::set_var("ZPAQ_GUI_CONFIG", &path);
    path
}

fn load_fixture(name: &str) -> Option<Value> {
    let path = fixtures_dir().join(name);
    if !path.exists() {
        eprintln!("SKIP: фикстура {} не найдена — запустите gen_cmd_fixtures.py", name);
        return None;
    }
    let text = std::fs::read_to_string(&path).expect("читать фикстуру");
    Some(serde_json::from_str(&text).expect("парсить фикстуру"))
}

fn str_vec(v: &Value) -> Vec<String> {
    v.as_array()
        .expect("список строк")
        .iter()
        .map(|x| x.as_str().expect("строка").to_string())
        .collect()
}

#[test]
fn create_cmd_matches_python() {
    let Some(cases) = load_fixture("cmd_cases.json") else { return; };
    let mut checked = 0;
    for case in cases.as_array().expect("массив кейсов") {
        if case["kind"].as_str() != Some("create") {
            continue;
        }
        let name = case["name"].as_str().unwrap_or("?");
        let srcs = str_vec(&case["srcs"]);
        let dest = case["dest"].as_str().unwrap_or("");
        let password = case["password"].as_str();
        let expected = str_vec(&case["expected"]);
        let got = cmdline::build_create_cmd(
            case["zpaq"].as_str().unwrap_or(""),
            &case["settings"],
            &srcs,
            dest,
            password,
        );
        assert_eq!(got, expected, "create-кейс {}", name);
        let expected_line = case["expected_cmdline"].as_str().unwrap_or("");
        let got_line = log::safe_cmdline(&got, password);
        assert_eq!(got_line, expected_line, "cmdline create-кейса {}", name);
        checked += 1;
    }
    assert!(checked > 0, "в фикстурах нет create-кейсов");
}

#[test]
fn test_cmd_matches_python() {
    let Some(cases) = load_fixture("cmd_cases.json") else { return; };
    let mut checked = 0;
    for case in cases.as_array().expect("массив кейсов") {
        if case["kind"].as_str() != Some("test") {
            continue;
        }
        let name = case["name"].as_str().unwrap_or("?");
        let dest = case["dest"].as_str().unwrap_or("");
        let password = case["password"].as_str();
        let test_mode = case["test_mode"].as_str();
        let tmp_dir = case["tmp_dir"].as_str();
        let sources = case
            .get("sources")
            .and_then(|v| v.as_array())
            .map(|a| {
                a.iter()
                    .map(|x| x.as_str().unwrap_or("").to_string())
                    .collect::<Vec<String>>()
            })
            .unwrap_or_default();
        let expected = str_vec(&case["expected"]);
        let got = cmdline::build_test_cmd(
            case["zpaq"].as_str().unwrap_or(""),
            dest,
            password,
            test_mode,
            tmp_dir,
            &sources,
            case.get("settings"),
        );
        assert_eq!(got, expected, "test-кейс {}", name);
        checked += 1;
    }
    assert!(checked > 0, "в фикстурах нет test-кейсов");
}

#[test]
fn container_normalization_matches_python() {
    let Some(case) = load_fixture("container_case.json") else { return; };
    let expected = case["expected"].clone();
    let got = tasks::validate(&case["raw"])
        .expect("Python-эталон должен проходить валидацию");
    assert_eq!(got, expected, "нормализация контейнера");

    let job_id = case["job_id"].as_str().expect("job_id");
    isolate_config("container");
    let (work, job) = tasks::find_job(&got, job_id)
        .unwrap_or_else(|| panic!("задание {} не найдено в нормализованном контейнере", job_id));
    let got_settings = tasks::job_to_runnable_settings(work, job);
    assert_eq!(
        got_settings, case["expected_settings"],
        "job_to_runnable_settings для {}",
        job_id
    );
}

#[test]
fn foreign_container_becomes_empty() {
    let bad = serde_json::json!({"format": "nope", "works": []});
    let got = tasks::validate(&bad);
    assert!(got.is_none(), "чужой format должен давать None");

    let got = tasks::load_container(PathBuf::from("Z:/no/such/file.rzp").as_path());
    assert_eq!(got["format"].as_str(), Some("rizpaq.tasks"));
    assert_eq!(got["version"].as_i64(), Some(1));
    assert_eq!(got["works"].as_array().map(|a| a.len()), Some(0));
    assert!(got["created"].is_string());
}

#[test]
fn transliteration_matches_reference() {
    assert!(!naming::has_non_latin("plain-zpaq.1"));
    assert!(naming::has_non_latin("архив"));
    assert_eq!(naming::transliterate("Архив-2026"), "arhiv-2026");
    assert_eq!(naming::transliterate("Ёлка Жучок"), "yolka zhuchok");
    assert_eq!(naming::transliterate("汉 Ω"), " ");
    assert_eq!(naming::transliterate("a_b_"), "a_b_");
}

#[test]
fn restore_mode_and_copy_failed_reason_survive_container_roundtrip() {
    // Python держит оба значения в TEST_MODES / JOB_REASONS. В Rust списки
    // были короче: `restore` при чтении контейнера превращался в `full`
    // (автотест восстановления становился недостижим), а причина
    // `copy_failed` выбрасывалась в update_job_meta — дерево показывало
    // безликую «Ошибку» вместо «Вторая копия не создана».
    let raw = serde_json::json!({
        "format": "rizpaq.tasks",
        "works": [{
            "id": "w1",
            "jobs": [{
                "id": "j1",
                "action": "test",
                "test_mode": "restore",
            }],
        }],
    });
    let mut container = tasks::validate(&raw).expect("валидный контейнер");
    let work = container["works"][0].clone();
    let job = work["jobs"][0].clone();
    isolate_config("restore");
    let settings = tasks::job_to_runnable_settings(&work, &job);
    assert_eq!(
        settings["test_mode"].as_str(),
        Some("restore"),
        "test_mode=restore должен доходить до раннера"
    );

    assert!(tasks::update_job_meta(
        &mut container,
        "j1",
        "error",
        Some("copy_failed")
    ));
    assert_eq!(
        container["works"][0]["jobs"][0]["last_reason"].as_str(),
        Some("copy_failed"),
        "причина неудачной второй копии должна попадать в контейнер"
    );
}
