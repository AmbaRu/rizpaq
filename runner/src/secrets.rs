
// Чтение хранилища паролей и токенов secrets.dat.
//
// Формат и ключи повторяют core/secret_store.py и core/archive_id.py:
//   файл  = "RZSD" | VERSION | 0 0 0 | u32 LE длина blob | blob(DPAPI)
//   ключ  = "id:<sha256(первые 64 КиБ архива)[:32]>" либо
//           "path:<normcase(abspath)>", если файла архива ещё нет.
//
// Шифрование делает DPAPI под текущим пользователем, поэтому читать файл
// может только тот же пользователь на той же машине. Для планировщика это
// как раз то, что нужно: задание запускается от того же пользователя.
//
// Если файл отсутствует, повреждён или DPAPI не отдал данные, модуль молча
// возвращает пустое хранилище и пишет причину в password_store.log — так же,
// как это делает Python.

use serde_json::{json, Map, Value};
use std::ffi::c_void;
use std::io::Read;
use std::path::{Path, PathBuf};

pub const STORE_NAME: &str = "secrets.dat";
const MAGIC: &[u8; 4] = b"RZSD";
const VERSION: u8 = 1;
const ENTROPY: &[u8] = b"RizpaqSecretsV1";
const SAMPLE_SIZE: usize = 64 * 1024;
const ID_LEN: usize = 32;
const CRYPTPROTECT_UI_FORBIDDEN: u32 = 0x1;
const REPORT_NAME: &str = "password_store.log";

#[repr(C)]
struct DataBlob {
    cb_data: u32,
    pb_data: *mut u8,
}

#[link(name = "crypt32")]
extern "system" {
    fn CryptProtectData(
        p_data_in: *const DataBlob,
        descr: *const u16,
        entropy: *const DataBlob,
        reserved: *mut c_void,
        prompt: *mut c_void,
        flags: u32,
        p_data_out: *mut DataBlob,
    ) -> i32;
    fn CryptUnprotectData(
        p_data_in: *const DataBlob,
        descr: *mut *mut u16,
        entropy: *const DataBlob,
        reserved: *mut c_void,
        prompt: *mut c_void,
        flags: u32,
        p_data_out: *mut DataBlob,
    ) -> i32;
}

#[link(name = "kernel32")]
extern "system" {
    fn LocalFree(h_mem: *mut c_void) -> *mut c_void;
}

#[link(name = "bcrypt")]
extern "system" {
    fn BCryptOpenAlgorithmProvider(
        ph_algorithm: *mut *mut c_void,
        psz_algorithm: *const u16,
        psz_implementation: *const u16,
        dw_flags: u32,
    ) -> i32;
    fn BCryptGetProperty(
        h_object: *const c_void,
        psz_property: *const u16,
        pb_output: *mut u8,
        cb_output: u32,
        pcb_result: *mut u32,
        dw_flags: u32,
    ) -> i32;
    fn BCryptCreateHash(
        h_algorithm: *mut c_void,
        ph_hash: *mut *mut c_void,
        pb_hash_object: *mut u8,
        cb_hash_object: u32,
        pb_secret: *mut u8,
        cb_secret: u32,
        dw_flags: u32,
    ) -> i32;
    fn BCryptHashData(
        h_hash: *mut c_void,
        pb_input: *mut u8,
        cb_input: u32,
        dw_flags: u32,
    ) -> i32;
    fn BCryptFinishHash(
        h_hash: *mut c_void,
        pb_output: *mut u8,
        cb_output: u32,
        dw_flags: u32,
    ) -> i32;
    fn BCryptDestroyHash(h_hash: *mut c_void) -> i32;
    fn BCryptCloseAlgorithmProvider(h_algorithm: *mut c_void, dw_flags: u32) -> i32;
}

fn wide(text: &str) -> Vec<u16> {
    text.encode_utf16().chain(std::iter::once(0)).collect()
}

fn report(message: &str) {
    crate::cfg::write_error_log_named(message, REPORT_NAME);
}

fn unprotect(blob: &[u8]) -> Option<Vec<u8>> {
    if blob.is_empty() {
        return None;
    }
    let mut data = blob.to_vec();
    let mut entropy = ENTROPY.to_vec();
    let input = DataBlob {
        cb_data: data.len() as u32,
        pb_data: data.as_mut_ptr(),
    };
    let optional_entropy = DataBlob {
        cb_data: entropy.len() as u32,
        pb_data: entropy.as_mut_ptr(),
    };
    let mut output = DataBlob {
        cb_data: 0,
        pb_data: std::ptr::null_mut(),
    };
    let ok = unsafe {
        CryptUnprotectData(
            &input,
            std::ptr::null_mut(),
            &optional_entropy,
            std::ptr::null_mut(),
            std::ptr::null_mut(),
            CRYPTPROTECT_UI_FORBIDDEN,
            &mut output,
        )
    };
    if ok == 0 || output.pb_data.is_null() {
        return None;
    }
    let plain = unsafe { std::slice::from_raw_parts(output.pb_data, output.cb_data as usize) }
        .to_vec();
    unsafe {
        LocalFree(output.pb_data as *mut c_void);
    }
    Some(plain)
}

fn protect(plain: &[u8]) -> Option<Vec<u8>> {
    if plain.is_empty() {
        return None;
    }
    let mut data = plain.to_vec();
    let mut entropy = ENTROPY.to_vec();
    let input = DataBlob {
        cb_data: data.len() as u32,
        pb_data: data.as_mut_ptr(),
    };
    let optional_entropy = DataBlob {
        cb_data: entropy.len() as u32,
        pb_data: entropy.as_mut_ptr(),
    };
    let mut output = DataBlob {
        cb_data: 0,
        pb_data: std::ptr::null_mut(),
    };
    let ok = unsafe {
        CryptProtectData(
            &input,
            std::ptr::null(),
            &optional_entropy,
            std::ptr::null_mut(),
            std::ptr::null_mut(),
            CRYPTPROTECT_UI_FORBIDDEN,
            &mut output,
        )
    };
    if ok == 0 || output.pb_data.is_null() {
        return None;
    }
    let sealed =
        unsafe { std::slice::from_raw_parts(output.pb_data, output.cb_data as usize) }.to_vec();
    unsafe {
        LocalFree(output.pb_data as *mut c_void);
    }
    Some(sealed)
}

fn sha256(data: &[u8]) -> Option<[u8; 32]> {
    let algorithm = wide("SHA256");
    let mut handle: *mut c_void = std::ptr::null_mut();
    let status = unsafe {
        BCryptOpenAlgorithmProvider(
            &mut handle,
            algorithm.as_ptr(),
            std::ptr::null(),
            0,
        )
    };
    if status != 0 || handle.is_null() {
        return None;
    }
    let digest = sha256_with(handle, data);
    unsafe {
        BCryptCloseAlgorithmProvider(handle, 0);
    }
    digest
}

fn sha256_with(algorithm: *mut c_void, data: &[u8]) -> Option<[u8; 32]> {
    let property = wide("ObjectLength");
    let mut object_len: u32 = 0;
    let mut written: u32 = 0;
    let status = unsafe {
        BCryptGetProperty(
            algorithm,
            property.as_ptr(),
            &mut object_len as *mut u32 as *mut u8,
            std::mem::size_of::<u32>() as u32,
            &mut written,
            0,
        )
    };
    if status != 0 || object_len == 0 {
        return None;
    }

    let mut hash_object = vec![0u8; object_len as usize];
    let mut hash: *mut c_void = std::ptr::null_mut();
    let status = unsafe {
        BCryptCreateHash(
            algorithm,
            &mut hash,
            hash_object.as_mut_ptr(),
            object_len,
            std::ptr::null_mut(),
            0,
            0,
        )
    };
    if status != 0 || hash.is_null() {
        return None;
    }

    let mut digest = [0u8; 32];
    let ok = unsafe {
        BCryptHashData(hash, data.as_ptr() as *mut u8, data.len() as u32, 0) == 0
            && BCryptFinishHash(hash, digest.as_mut_ptr(), digest.len() as u32, 0) == 0
    };
    unsafe {
        BCryptDestroyHash(hash);
    }
    if ok {
        Some(digest)
    } else {
        None
    }
}

fn hex_lower(bytes: &[u8]) -> String {
    let mut out = String::with_capacity(bytes.len() * 2);
    for byte in bytes {
        out.push_str(&format!("{:02x}", byte));
    }
    out
}

pub fn archive_id(path: &str) -> Option<String> {
    let trimmed = path.trim();
    if trimmed.is_empty() {
        return None;
    }
    let mut file = std::fs::File::open(trimmed).ok()?;
    let mut sample = Vec::with_capacity(SAMPLE_SIZE);
    if file.by_ref().take(SAMPLE_SIZE as u64).read_to_end(&mut sample).is_err() {
        return None;
    }
    if sample.is_empty() {
        return None;
    }
    let digest = sha256(&sample)?;
    let text = hex_lower(&digest);
    Some(text[..ID_LEN].to_string())
}

pub fn key_for(archive_path: &str) -> String {
    match archive_id(archive_path) {
        Some(id) => format!("id:{}", id),
        None => format!("path:{}", crate::pwstore::norm_key(archive_path)),
    }
}

pub fn default_path() -> Option<PathBuf> {
    crate::cfg::config_path()?
        .parent()
        .map(|dir| dir.join(STORE_NAME))
}

fn normalise(data: &Value) -> Map<String, Value> {
    let mut archives = Map::new();
    if let Some(map) = data.get("archives").and_then(Value::as_object) {
        for (key, value) in map {
            if key.is_empty() {
                continue;
            }
            if let Some(text) = value.as_str() {
                if !text.is_empty() {
                    archives.insert(key.clone(), json!(text));
                }
            }
        }
    }
    let mut out = Map::new();
    out.insert("archives".into(), Value::Object(archives));
    for name in ["smtp_password", "telegram_token"] {
        let text = data.get(name).and_then(Value::as_str).unwrap_or("");
        out.insert(name.into(), json!(text));
    }
    out
}

pub fn load(path: Option<&Path>) -> Map<String, Value> {
    let target = match path {
        Some(p) => p.to_path_buf(),
        None => match default_path() {
            Some(p) => p,
            None => return normalise(&Value::Null),
        },
    };
    read_store(&target)
}

fn read_store(target: &Path) -> Map<String, Value> {
    let raw = match std::fs::read(target) {
        Ok(raw) => raw,
        Err(_) => return normalise(&Value::Null),
    };
    if raw.len() < 12 || &raw[..4] != MAGIC || raw[4] != VERSION {
        report(&format!(
            "файл секретов не будет прочитан: {} (неизвестный формат)",
            target.display()
        ));
        return normalise(&Value::Null);
    }
    let length = u32::from_le_bytes([raw[8], raw[9], raw[10], raw[11]]) as usize;
    if raw.len() < 12 + length {
        report(&format!(
            "файл секретов не будет прочитан: {} (усечённый blob)",
            target.display()
        ));
        return normalise(&Value::Null);
    }
    let plain = match unprotect(&raw[12..12 + length]) {
        Some(plain) => plain,
        None => {
            report(&format!(
                "файл секретов не будет прочитан: {} (DPAPI не расшифровал данные)",
                target.display()
            ));
            return normalise(&Value::Null);
        }
    };
    let parsed: Value = match serde_json::from_slice(&plain) {
        Ok(value) => value,
        Err(e) => {
            report(&format!(
                "файл секретов не будет прочитан: {} (не JSON: {})",
                target.display(),
                e
            ));
            return normalise(&Value::Null);
        }
    };
    normalise(&parsed)
}

pub fn get_archive_password(archive_path: &str) -> Option<String> {
    lookup(archive_path, None)
}

fn lookup(archive_path: &str, store: Option<&Path>) -> Option<String> {
    let data = load(store);
    let key = key_for(archive_path);
    data.get("archives")
        .and_then(Value::as_object)
        .and_then(|archives| archives.get(key.as_str()))
        .and_then(Value::as_str)
        .filter(|password| !password.is_empty())
        .map(|password| password.to_string())
}

// Атомарная запись: DPAPI-блоб + заголовок RZSD во временный файл рядом,
// затем rename поверх. Так же пишет Python (core/secret_store.py::save).
fn save(data: &Map<String, Value>, path: &Path) -> Option<String> {
    let text = match serde_json::to_string(data) {
        Ok(t) => t,
        Err(e) => return Some(format!("не удалось сохранить секреты: ValueError: {}", e)),
    };
    let sealed = match protect(text.as_bytes()) {
        Some(s) => s,
        None => {
            return Some(
                "не удалось сохранить секреты: DPAPI не зашифровал данные".to_string(),
            )
        }
    };
    let mut raw = Vec::with_capacity(12 + sealed.len());
    raw.extend_from_slice(MAGIC);
    raw.extend_from_slice(&[VERSION, 0, 0, 0]);
    raw.extend_from_slice(&(sealed.len() as u32).to_le_bytes());
    raw.extend_from_slice(&sealed);

    let parent = match path.parent() {
        Some(p) if !p.as_os_str().is_empty() => p.to_path_buf(),
        _ => PathBuf::from("."),
    };
    if let Err(e) = std::fs::create_dir_all(&parent) {
        return Some(format!(
            "не удалось сохранить секреты в {}: OSError: {}",
            path.display(),
            e
        ));
    }
    let nanos = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map(|d| d.as_nanos())
        .unwrap_or(0);
    let tmp = parent.join(format!(
        ".rizpaq_secrets_{}_{:x}.tmp",
        std::process::id(),
        nanos
    ));
    let written = std::fs::write(&tmp, &raw).and_then(|()| std::fs::rename(&tmp, path));
    match written {
        Ok(()) => None,
        Err(e) => {
            let _ = std::fs::remove_file(&tmp);
            Some(format!(
                "не удалось сохранить секреты в {}: OSError: {}",
                path.display(),
                e
            ))
        }
    }
}

pub fn set_archive_password(archive_path: &str, password: Option<&str>) {
    write_store(archive_path, password, None);
}

pub fn set_archive_password_at(
    archive_path: &str,
    password: Option<&str>,
    store: Option<&Path>,
) {
    write_store(archive_path, password, store);
}

pub fn get_archive_password_at(archive_path: &str, store: Option<&Path>) -> Option<String> {
    lookup(archive_path, store)
}

fn write_store(archive_path: &str, password: Option<&str>, store: Option<&Path>) {
    let target = match store {
        Some(p) => p.to_path_buf(),
        None => match default_path() {
            Some(p) => p,
            None => {
                report("не удалось сохранить пароль: путь secrets.dat не определён");
                return;
            }
        },
    };
    let mut data = load(Some(&target));
    let key = key_for(archive_path);
    let mut archives = Map::new();
    if let Some(existing) = data.get("archives").and_then(Value::as_object) {
        archives = existing.clone();
    }
    match password {
        Some(text) if !text.is_empty() => {
            archives.insert(key, json!(text));
        }
        _ => {
            archives.remove(&key);
        }
    }
    data.insert("archives".to_string(), Value::Object(archives));
    if let Some(problem) = save(&data, &target) {
        report(&problem);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn temp_dir(tag: &str) -> PathBuf {
        let dir = std::env::temp_dir().join(format!(
            "rizpaq_secrets_{}_{}",
            tag,
            std::process::id()
        ));
        std::fs::create_dir_all(&dir).expect("создать временный каталог");
        dir
    }

    #[test]
    fn sha256_matches_reference_vectors() {
        let empty = sha256(b"").expect("SHA-256 через bcrypt.dll");
        assert_eq!(
            hex_lower(&empty),
            "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
        );
        let abc = sha256(b"abc").expect("SHA-256 через bcrypt.dll");
        assert_eq!(
            hex_lower(&abc),
            "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
        );
    }

    #[test]
    fn archive_id_is_first_32_hex_of_sample() {
        let dir = temp_dir("id");
        let file = dir.join("a.bin");
        std::fs::write(&file, b"abc").expect("записать файл");
        let id = archive_id(file.to_str().expect("путь")).expect("id");
        assert_eq!(id, "ba7816bf8f01cfea414140de5dae2223");
        assert_eq!(id.len(), ID_LEN);
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn missing_archive_falls_back_to_path_key() {
        let missing = "Z:\\no\\such\\archive.zpaq";
        let key = key_for(missing);
        assert_eq!(key, format!("path:{}", crate::pwstore::norm_key(missing)));
        assert!(key.starts_with("path:"));
    }

    #[test]
    fn broken_store_reads_as_empty() {
        let dir = temp_dir("bad");
        let path = dir.join(STORE_NAME);
        std::fs::write(&path, b"JUNK").expect("записать мусор");
        let data = load(Some(&path));
        assert_eq!(
            data.get("archives").and_then(Value::as_object).map(|a| a.len()),
            Some(0)
        );

        std::fs::write(
            &path,
            [b"RZSD".as_ref(), &[1, 0, 0, 0], &[9, 0, 0, 0], b"short"].concat(),
        )
        .expect("записать усечённый blob");
        let data = load(Some(&path));
        assert_eq!(
            data.get("archives").and_then(Value::as_object).map(|a| a.len()),
            Some(0)
        );
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn unprotect_rejects_garbage() {
        assert!(unprotect(b"").is_none());
        assert!(unprotect(b"not-a-dpapi-blob").is_none());
    }

    // Взаимодействие с настоящим DPAPI: пишем нашим save, читаем нашим load.
    #[test]
    fn store_roundtrip_through_real_dpapi() {
        let dir = temp_dir("roundtrip");
        let path = dir.join(STORE_NAME);
        let payload = json!({
            "archives": {
                "id:abcdef": "секрет123",
                "path:c:\\data\\a.zpaq": "pw2",
                "path:": ""
            },
            "smtp_password": "mail-secret",
            "telegram_token": ""
        });
        let map = match payload {
            Value::Object(m) => m,
            _ => unreachable!("объект"),
        };
        assert!(save(&map, &path).is_none(), "save");

        let data = load(Some(&path));
        assert_eq!(
            data.get("archives")
                .and_then(|a| a.get("id:abcdef"))
                .and_then(Value::as_str),
            Some("секрет123")
        );
        assert_eq!(
            data.get("archives")
                .and_then(|a| a.get("path:c:\\data\\a.zpaq"))
                .and_then(Value::as_str),
            Some("pw2")
        );
        assert_eq!(
            data.get("smtp_password").and_then(Value::as_str),
            Some("mail-secret")
        );
        assert_eq!(
            data.get("archives").and_then(Value::as_object).map(|a| a.len()),
            Some(2),
            "пустые значения не должны попадать в хранилище"
        );
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn set_and_remove_archive_password() {
        let dir = temp_dir("write");
        let store = dir.join(STORE_NAME);
        let first = dir.join("a.zpaq");
        let second = dir.join("b.zpaq");
        std::fs::write(&first, b"one").expect("архив");
        std::fs::write(&second, b"two").expect("архив");
        let first_path = first.to_str().expect("путь").to_string();
        let second_path = second.to_str().expect("путь").to_string();

        set_archive_password_at(&first_path, Some("пароль-1"), Some(&store));
        assert_eq!(
            get_archive_password_at(&first_path, Some(&store)).as_deref(),
            Some("пароль-1")
        );

        set_archive_password_at(&second_path, Some("пароль-2"), Some(&store));
        assert_eq!(
            get_archive_password_at(&first_path, Some(&store)).as_deref(),
            Some("пароль-1"),
            "запись второго пароля не должна терять первый"
        );
        assert_eq!(
            get_archive_password_at(&second_path, Some(&store)).as_deref(),
            Some("пароль-2")
        );

        let raw = std::fs::read(&store).expect("файл хранилища");
        assert_eq!(&raw[..4], MAGIC, "формат файла как у Python");
        assert_eq!(raw[4], VERSION);

        set_archive_password_at(&first_path, None, Some(&store));
        assert_eq!(get_archive_password_at(&first_path, Some(&store)), None);
        assert_eq!(
            get_archive_password_at(&second_path, Some(&store)).as_deref(),
            Some("пароль-2")
        );
        let _ = std::fs::remove_dir_all(&dir);
    }

    // Ручная сверка с Python: cargo test -- --ignored --nocapture write_store
    #[test]
    #[ignore]
    fn write_store_for_python_check() {
        let dir = std::env::temp_dir().join(format!(
            "rizpaq_secrets_py_{}",
            std::process::id()
        ));
        let _ = std::fs::remove_dir_all(&dir);
        std::fs::create_dir_all(&dir).expect("каталог");
        let store = dir.join(STORE_NAME);
        let archive = dir.join("py.zpaq");
        std::fs::write(&archive, b"python-side archive").expect("архив");
        let archive_path = archive.to_str().expect("путь").to_string();
        set_archive_password_at(&archive_path, Some("пароль-из-rust"), Some(&store));
        println!("STORE={}", store.display());
        println!("ARCHIVE={}", archive_path);
    }

    // Запускать вручную: cargo test -- --ignored --nocapture
    #[test]
    #[ignore]
    fn real_store_contains_archives() {
        let data = load(None);
        let archives = data
            .get("archives")
            .and_then(Value::as_object)
            .map(|a| a.len())
            .unwrap_or(0);
        println!("записей в secrets.dat: {}", archives);
        println!(
            "путь: {:?}",
            default_path().map(|p| p.display().to_string())
        );
        // Сверка ключа с Python: RIZPAQ_KEY_PROBE=<любой файл>
        if let Ok(probe) = std::env::var("RIZPAQ_KEY_PROBE") {
            println!("файл: {:?}", probe);
            println!("id: {:?}", archive_id(&probe));
            println!("ключ: {}", key_for(&probe));
            println!("пароль найден: {}", get_archive_password(&probe).is_some());
            println!(
                "длина пароля: {:?}",
                get_archive_password(&probe).map(|p| p.chars().count())
            );
        }
    }
}
