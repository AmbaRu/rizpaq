Rizpaq 3.9.0 — disk images, SFTP, surface test and SSD verification

1. Disk images (Archive > Disk images...). Create a versioned image of a partition with the engine's -image mode, a bootable backup of the whole PC with ac (optionally -all), and export or restore an image to VHDX/VHD/VMDK/RAW with image/xc. Options: -until version, -raw, -ssd, overwrite and password. The GUI writes only virtual disk files and never selects physical drives. Administrator rights are usually required.

2. SFTP upload (Archive > Upload archive to SFTP...). Sends an archive with the built-in sftp upload and, optionally, checks it with sftp verify. Supports host, port, user, password or SSH key, remote folder and speed limit. Passwords are masked in logs.

3. Faster verification with -ssd. The check dialog and check jobs have a "Multi-threaded verification (SSD/NVMe only)" option that adds -ssd for verify and verify_fs. Supported in the GUI, the headless command builder and the Rust task runner. Do not use it on spinning disks.

4. Disk/USB surface test (Archive > Disk/USB surface test...). Runs f <target> -test as a read-only health scan with live output and cancel.

5. Rizpaq is optional. README now has a dedicated section explaining that Rizpaq is a convenience layer over zpaqfranz and archives are standard: they can be extracted without Rizpaq. It includes the commands for listing, checking and extracting, the password environment variable, and links to the official zpaqfranz site and command reference.

Technical: new tests cover disk images, SFTP, surface test, -ssd and the README extraction commands (checked against the bundled engine); Rust runner parity updated. Verified: 161 of 162 test modules pass (the old test_proc_health fails on this machine and is unrelated); the runner passes 102 tests.

If you have version 3.8.0 installed, the auto-updater will offer 3.9.0.

---

Rizpaq 3.9.0 — образы дисков, SFTP, тест поверхности и ускоренная проверка SSD

1. Образы дисков (Архив > Образы дисков...). Создание версионного образа раздела (-image), загрузочный бэкап всего ПК (ac, при необходимости -all), экспорт и восстановление образа в VHDX/VHD/VMDK/RAW (image/xc). Параметры: версия -until, -raw, -ssd, перезапись и пароль. Интерфейс пишет только файлы виртуальных дисков и никогда не выбирает физические диски. Обычно нужны права администратора.

2. Загрузка на SFTP (Архив > Загрузить архив на SFTP...). Отправляет архив встроенной командой sftp upload и по желанию проверяет его через sftp verify. Поддерживаются сервер, порт, пользователь, пароль или SSH-ключ, удалённая папка и ограничение скорости. Пароли скрываются в журнале.

3. Ускоренная проверка с -ssd. В окне проверки и заданиях проверки появился флажок «Многопоточная проверка (только SSD/NVMe)», который добавляет -ssd для режимов verify и verify_fs. Поддержано в GUI, headless-сборщике команд и Rust task runner. Не используйте на жёстких дисках.

4. Тест поверхности диска/флешки (Архив > Тест поверхности диска/флешки...). Запускает f <цель> -test в режиме только чтения с живым выводом и возможностью отмены.

5. Rizpaq можно не использовать. В README появился отдельный раздел о том, что Rizpaq — надстройка над zpaqfranz, а архивы стандартные и извлекаются без Rizpaq. Там есть команды для просмотра, проверки и извлечения, переменная окружения для пароля и ссылки на официальный сайт zpaqfranz и справочник команд.

Технически: добавлены тесты для образов дисков, SFTP, теста поверхности, -ssd и команд извлечения из README (проверены на встроенном движке); паритет с Rust runner обновлён. Проверено: 161 из 162 файлов тестов проходят (старый test_proc_health не проходит на этой машине и к выпуску не относится); раннер проходит 102 теста.

Если у вас установлена версия 3.8.0, автообновление предложит 3.9.0.

Архив: Rizpaq-3.9.0-win64.zip
SHA-256: E33F74A3BE2EA3D8C282DE03C023D2F69ABC48CE661D3272B8DEA9D0E551B126
Размер: 58,818,754 байт
