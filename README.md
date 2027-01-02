# Rizpaq

**Archives with a memory. Backups on autopilot. One window for all of it.**

Rizpaq puts the full power of [zpaqfranz](https://github.com/fcorbelli/zpaqfranz) — file versions, global deduplication, some of the best compression available — behind a familiar Windows interface. It also opens ZIP, 7z and RAR, converts them to ZPAQ, wraps any archive in a PAR2 recovery set, and can **mount a `.zpaq` as a folder or a drive** without extracting a single file.

No console. No scripts. No setup: three engines — zpaqfranz 67.1, 7-Zip and PAR2 — are already inside.


**Current release: 3.8.0** · Windows 10/11 · 12 languages · 8 themes · runs portable from a USB stick

**New in 3.8.0:** the built-in engine is **zpaqfranz 67.1** — a backup no longer marks files of an unreadable folder as deleted, retention checks the whole archive before writing, checks and extraction show live progress with a real time left, and `(with warnings)` results are warnings instead of failures. Version 3.7.0 added full job logs, threads and priority; 3.6.0 added **Archive → Check all…**.

### Rizpaq is optional — the archives are standard

Rizpaq is a convenience shell over [zpaqfranz](https://github.com/fcorbelli/zpaqfranz), not a new archive format. Every `.zpaq` it creates is an ordinary zpaqfranz archive: you can list it, test it and extract it with zpaqfranz alone, **without Rizpaq**. Rizpaq adds convenience and speed — a visual tree, versions, schedules, PAR2, search and notifications — but it is never required to get your files back. Only Rizpaq's service files (`tasks.rzp`, `secrets.dat`, `.rzpr`) are specific to the application; the archive itself is not.

How to extract without Rizpaq:

1. Download zpaqfranz from the official site — <https://www.francocorbelli.it/zpaqfranz/home.html> (source code, builds and documentation: <https://github.com/fcorbelli/zpaqfranz>).
2. Detailed command reference: <https://github.com/fcorbelli/zpaqfranz/wiki/Command>; built-in help: `zpaqfranz h x`.
3. Run from a terminal:

   ```
   zpaqfranz l backup.zpaq
   zpaqfranz i backup.zpaq
   zpaqfranz t backup.zpaq
   zpaqfranz x backup.zpaq -to C:\restore
   zpaqfranz x backup.zpaq -to C:\restore -until 3
   zpaqfranz x backup.zpaq -to C:\restore -all
   ```

   `l` lists files of the latest version, `i` lists versions, `t` checks the archive, `x` extracts; `-until N` chooses one version and `-all` restores all versions. For an encrypted archive set `FRANZKEY` to the password before extracting (or pass `-key <password>`); without Franzen encryption a plain zpaq 7.15 can extract the archive too.

PAR2, password recovery files and the key details are in [doc/restore.md](doc/restore.md). No Rizpaq installation or running copy is needed for any of the commands above.

---

## Why it feels different

### Every file gets a history — not just a snapshot

An ordinary archive is one frozen moment. ZPAQ archives are a *timeline*: each run adds a version, and identical content is stored **once** across files, versions and years. A 50 GB photo library that changes by 200 MB a month becomes ~51 GB with twelve restore points — not a 600 GB pile of copies.

Rizpaq makes that timeline visible: open an archive, click a version, see the folder as it looked that day, compare two versions, or pull one file back from six months ago without touching the rest.

### Managed backup sets — volumes that behave like one archive

Need more than a single file? The create dialog can use the engine's `backup` command: instead of one `name.zpaq`, you get numbered parts `name_00000001.zpaq`, `name_00000002.zpaq`, … plus service indexes. Later runs **append a part** instead of overwriting. Rizpaq checks the set with `testbackup`, browses and restores versions through the mask, protects each part with its own PAR2 set (skipping unchanged volumes), and can **consolidate** everything into one ordinary archive (`m <mask> <output> -verify`).

The limits are stated honestly: no SFX or version retention for a set, and a password change requires merging first. A password set at creation encrypts the parts and the index just as usual.

### Version ranges — take exactly the slice you need

`-range` filters a multi-volume listing down to the versions you care about. **Extract version range…** pulls only the files added or changed in those versions; right-click a file or folder to extract *several of its versions* into numbered folders like `00000002/`, `00000003/`. You get the past you asked for, not a whole archive dumped on disk.

### Keep the history you need — without gambling with the original

Retention follows a GFS rule such as `7d4w12my` (one version for each of the last 7 days, 4 weeks, 12 months and every year) or simply `10last`. **Archive → Version retention** first runs `repack -test` — a dry run that shows which versions would be kept and writes nothing. Only after you confirm does Rizpaq write a new archive to a temporary file, read it back, verify it and then replace the original. Since 3.8.0 the engine checks the whole archive before writing, so a damaged source never produces a "cleaned" copy. If any step fails, the original stays untouched.

### ⏱ Backups that actually run themselves

In the **Backup profile**, your plan is a tree of *works* (what to back up: sources, destination, password, masks) and *jobs* (how and when: compression, hash, check mode, VSS, schedule). One work can have a daily job with a full test, a monthly job without compression and a weekly job to a USB drive.

Schedule a job with one button — straight from the tree. Windows Task Scheduler then runs it **silently**: no window, no console, no popup. A single portable `tasks.rzp` file holds the entire plan; copy it to another machine and the plan moves with it.

New runs are skipped when nothing changed — both on continuous schedules (1–60 min) and on ordinary daily/weekly/monthly ones. No pointless versions, no noise.

### Proof, not hope

A backup you never restored is just a wish. Rizpaq offers **seven check modes** — from a fast block scan to a paranoid run that unpacks everything and compares every hash — plus PAR2 verification and a pre-flight that shows what a new backup would change before it writes anything.

**Archive → Check all…** walks the whole archive catalog and verifies every archive one by one in a single window: size, backup age, PAR2 state, the check result and the engine's own explanation for each failure. The whole result can be exported as an HTML report.

A **restore drill** extracts a random file and verifies its SHA-256 against the original: real evidence that the backup is restorable. Results land in the job log and show up in the tree; a damaged archive is reported as an error with the reason spelled out, never a green "OK".

A warning is not a failure. When the engine reports code 1 — a locked file skipped, a folder that could not be read, or a check that finished with warnings — the job stays successful; the warning is visible in the result dialog, the report and the log. An archive check is marked as failed only on a real error (code 2).

### Nothing fails silently — and success is visible too

A job that never reports is indistinguishable from a job that never ran. Rizpaq makes every outcome visible without nagging:

- **In the tree** — last run, status and outcome on every job row. "Busy" when another job holds the archive, "Error" with the reason spelled out; hover for the full explanation without opening a log.
- **On the dashboard** — one read-only page over every work and job: filter tiles with counts, a status donut, a PAR2 gauge, a 30-day run trend, a **"Needs attention"** card, run cards and a filterable table (all / OK / errors / busy / never run / no PAR2 / issues). Archive size, indexed file count, a 30-day growth line and a disk-fill forecast are there too. **Export report** saves the whole summary as a standalone HTML file — keep it or print it to PDF; Rizpaq sends it nowhere.
- **In your pocket** — Telegram notifications: off, errors only, or all results, for manual and scheduled runs alike. A failed send never turns a successful job into an error; the reason lands in `rizpaq_notify.log`.
- **In your inbox** — zpaqfranz email reports with the full log, after backup and verification jobs; with PAR2, one letter after all stages. A daily problem digest catches silent jobs, an outdated PAR2 set, low disk space and missing sources — a watchdog task can send it even when Rizpaq is never opened.
- **On screen** — a small "operation in progress" panel appears after 400 ms on long operations, with a Cancel button; one unified progress window shows percent, files, folders, size, speed, elapsed time, ETA and a live log.
- **At startup** — a digest of what happened since the last close: backups and checks, OK / errors / busy, with the last error.

### Passwords stay out of your logs

The key is passed to the engine through environment variables (`FRANZKEY`, `FRANZFRANZEN`), never on the command line, and every logged command masks passwords. (The engine has no environment variable for `-key2`, so the new password of a password change stays an argument.) If an encrypted archive is opened without the key, Rizpaq asks — three attempts in a row, with Cancel costing nothing — and then shows the engine's own answer instead of looping forever. The log records only the attempt number and password length, never the password.

Saved keys and tokens live in a single `secrets.dat` vault encrypted with Windows DPAPI, not in `tasks.rzp`. A password change writes a separate re-encrypted file and stores the new key only after it is in place; when a job is run by the Rust runner, it takes and stores keys in the same vault. A forgotten password cannot be recovered by any means — Rizpaq says so plainly in the dialog. Keep it somewhere separate from the archive.

### Mount an archive instead of unpacking it

**Archive → Mount** (new in 3.3.x) opens a `.zpaq` read-only through WinFsp — as a folder or a drive letter. Pick the latest version, all versions (`VER00000000…`), a specific version/date, or a range; passwords are supported.

A folder mount works for any user; a drive letter needs an administrator account. By default the mount is removed when Rizpaq closes — clear the checkbox to keep it. If WinFsp is missing, the dialog downloads a pinned, SHA-256-verified installer and asks for UAC. WinFsp is not bundled (separate license).

### One tool for ZIP, 7z and RAR too

Browse them like normal folders, extract a file or everything — then **convert to ZPAQ** in one click. An old RAR full of duplicates becomes a deduplicated, versioned archive, usually much smaller, ready for incremental updates from then on.

### Find a file — in this archive or in all of them

Inside an open archive, **Ctrl+F** searches file names and paths with `*` and `?` masks and a live match counter. No export, no console — just type.

Need the whole computer? **Archive → Search all archives** (**Ctrl+Shift+F**) looks through the local index of every archive Rizpaq knows about: plain text or a mask, results with archive, path, size, version and date. Double-click a match to open the archive where the file lives. It works even when no archive is open.

The index fills itself when you open an archive or when a scheduled backup creates one. To sweep your disks, open **Archive → All archives on this computer…**, add the folders, hit **Scan** — Rizpaq finds every `.zpaq` (multi-part sets become one row), reads their listings and makes them searchable. Already-indexed archives are skipped, so repeated scans stay fast; the folder list and the catalog survive an index reset.

---

## Two profiles, one program

Same engine, languages, themes, passwords and scheduler. Only the main panel changes.

| **Archiver** | **Backup** |
|---|---|
| Tree of drives, table of contents, breadcrumbs. Drop a folder in → get an archive. Double-click → get a file. Search, version filters, extract, compare, convert. | Two-level tree of works and jobs. Every work shows its archive size; every job shows its next run, last run and status. Run, edit and schedule right from the row. |

Switch instantly from the top bar or **Settings → Profile** — nothing you were doing is lost.

---

## The toolkit

**Create** — three-tab dialog, m0–m6 plus zstd levels and presets (`fast`, `m8l`, `good`, `m7`, `xl`) sorted by compression with speed hints, or a visual `-method` constructor with live preview, your choice of hash, include/exclude masks, encryption, multipart volumes or managed backup sets, SFX, VSS for locked files, threads (`-tN`) and below-normal or low priority, a verified second copy and a post-create check.

**Explore** — instant reopen from a local cache; version restore by file, folder, date or all versions; **version ranges** and safe GFS retention; side-by-side version comparison; **Ctrl+F** inside an archive and **Ctrl+Shift+F** across **all** archives; a catalog that finds `.zpaq` files in your folders and feeds the search index.

**Protect** — PAR2 sets that detect bit rot and can repair it; seven check modes with warnings kept distinct from failures; optional `-ssd` multi-threaded verification for SSDs/NVMe; **Check all…** over the whole catalog with an HTML report; scheduled check jobs and scheduled PAR2 checks; a protection dashboard with tiles, charts, run cards, a filterable table and HTML export.

**Disks and network** — versioned partition images and bootable whole-PC backups (`-image`, `ac`), export/restore to VHDX/VHD/VMDK/RAW (`image`, `xc`); upload archives to SFTP with optional verification; read-only disk/USB surface test (`f -test`).

**Automate** — silent scheduled jobs, continuous backup, skip-unchanged, safe repair after an interrupted run, Task Scheduler synchronization, per-job log control (short, full — a full engine log next to the archive with timestamps, masked secrets and the last 10 MiB — or off), threads and priority, and a Rust runner that keeps scheduled jobs identical to manual ones.

**Stay informed** — the protection dashboard, Telegram notifications and native zpaqfranz email reports, a daily problem digest with a watchdog task, a startup digest, a deduplication report, a 30-day growth chart with disk-fill forecast, and live CPU/memory/disk readings during long operations.

**Integrate** — right-click menu for `.zpaq`/`.zip`/`.7z`/`.rar`, drag & drop in both directions, file associations that need no admin rights, offline command reference, built-in updater and a portable mode (`portable.txt`).

---

## Quick start

1. Download the latest release and unpack it anywhere.
2. Run `Rizpaq.exe` — nothing to install.
3. **First archive in 30 seconds:** drop a folder into the window, press OK.
4. **First scheduled backup in a minute:** switch to **Backup**, create a work, hit **Schedule…** → *Daily at 02:00*. The job, the work and the Windows task appear immediately.
5. **Protect it:** right-click the archive → *Create PAR2 set…*, then *Check PAR2 set…* to confirm.

---

## Requirements & languages

- Windows 10 or 11. No external dependencies.
- Interface: English, Русский, Italiano, Deutsch, Français, Español, 中文, Português (Brasil), 日本語, Polski, Türkçe, 한국어. Add any other language with a `locales/<code>.json` file — no rebuild needed.
- Portable mode: create an empty `portable.txt` next to `Rizpaq.exe` and all settings, passwords, tasks and languages travel with the app.
- Updates: a daily background check over HTTPS with a SHA-256-verified download; one-click install that preserves your settings and rolls back on failure.

---

# Rizpaq (Русский)

**Архивы с историей. Бэкапы по расписанию. Одно окно на всё.**

Rizpaq выводит всю мощь [zpaqfranz](https://github.com/fcorbelli/zpaqfranz) — версии файлов, глобальную дедупликацию, одно из лучших сжатий — в привычный интерфейс Windows. Он также открывает ZIP, 7z и RAR, конвертирует их в ZPAQ, защищает любой архив набором PAR2 и умеет **монтировать `.zpaq` как папку или диск**, не распаковывая ни одного файла.

Ни консоли, ни скриптов, ни установки: три движка — zpaqfranz 67.1, 7-Zip и PAR2 — уже внутри.

**Текущая версия: 3.8.0** · Windows 10/11 · 12 языков · 8 тем · portable-режим с флешки

**Новое в 3.8.0:** встроенный движок — **zpaqfranz 67.1**: бэкап больше не помечает файлы нечитаемой папки удалёнными, ретенция проверяет весь архив перед записью, проверка и извлечение показывают живой прогресс с настоящим остатком времени, а `(with warnings)` считается предупреждением, а не провалом. В 3.7.0 появились полный журнал задания, потоки и приоритет; в 3.6.0 — «Архив → Проверить всё…».

### Rizpaq можно не использовать — архивы стандартные

Rizpaq — это надстройка над [zpaqfranz](https://github.com/fcorbelli/zpaqfranz), а не собственный формат архива. Любой созданный им `.zpaq` — обычный архив zpaqfranz: его можно посмотреть, проверить и извлечь одним zpaqfranz, **без Rizpaq**. Rizpaq нужен для удобства и скорости — дерево файлов, версии, расписание, PAR2, поиск и уведомления — но для восстановления файлов он не обязателен. К Rizpaq относятся только служебные файлы (`tasks.rzp`, `secrets.dat`, `.rzpr`); сам архив от программы не зависит.

Как извлечь файлы без Rizpaq:

1. Скачайте zpaqfranz с официального сайта — <https://www.francocorbelli.it/zpaqfranz/home.html> (исходники, сборки и документация: <https://github.com/fcorbelli/zpaqfranz>).
2. Подробная инструкция по командам: <https://github.com/fcorbelli/zpaqfranz/wiki/Command>; встроенная справка: `zpaqfranz h x` (или `zpaqfranz h x -ru`).
3. Выполните в командной строке:

   ```
   zpaqfranz l backup.zpaq
   zpaqfranz i backup.zpaq
   zpaqfranz t backup.zpaq
   zpaqfranz x backup.zpaq -to C:\restore
   zpaqfranz x backup.zpaq -to C:\restore -until 3
   zpaqfranz x backup.zpaq -to C:\restore -all
   ```

   `l` показывает файлы последней версии, `i` — список версий, `t` проверяет архив, `x` извлекает; `-until N` выбирает версию, `-all` восстанавливает все версии. Для зашифрованного архива задайте пароль в переменной `FRANZKEY` (или передайте `-key <пароль>`). Без Franzen-шифрования архив также открывает обычный zpaq 7.15.

PAR2, файлы восстановления пароля и подробности про ключи — в [doc/restore.md](doc/restore.md). Ни установка, ни запущенная копия Rizpaq для команд выше не нужны.

---

## Чем это отличается

### У каждого файла есть история, а не только копия

Обычный архив — один замороженный момент. ZPAQ-архив — это *временная линия*: каждый запуск добавляет версию, а одинаковое содержимое хранится **один раз** во всех файлах, версиях и годах. Библиотека фото на 50 ГБ, которая меняется на 200 МБ в месяц, станет архивом ~51 ГБ с двенадцатью точками восстановления, а не грудой копий на 600 ГБ.

Rizpaq делает эту историю видимой: открыл архив, кликнул версию — видишь папку такой, какой она была в тот день. Сравнил две версии, достал один файл из полугодовой давности, не трогая остальное.

### Управляемые backup-наборы — тома, которые ведут себя как один архив

Нужен не один файл? Диалог создания умеет использовать команду движка `backup`: вместо `name.zpaq` получаются пронумерованные части `name_00000001.zpaq`, `name_00000002.zpaq`, … и служебные индексы. Следующий запуск **добавляет часть**, а не перезаписывает старые. Rizpaq проверяет набор через `testbackup`, смотрит и восстанавливает версии по маске, защищает каждую часть своим набором PAR2 (неизменные тома пропускает), а командой **«Консолидация архива»** (`m <маска> <выход> -verify`) сливает всё в обычный архив.

Ограничения названы честно: SFX и ретенция версий для набора не работают, смена пароля требует предварительного слияния. Пароль, заданный при создании, шифрует части и индекс как обычно.

### Диапазоны версий — возьмите ровно нужный срез

`-range` сужает листинг многотомника до нужных версий. **«Извлечь диапазон версий…»** достаёт только файлы, добавленные или изменённые в выбранных версиях; правый клик по файлу или папке извлекает *несколько её версий* в пронумерованные папки `00000002/`, `00000003/`. Вы получаете нужное прошлое, а не вываливаете весь архив на диск.

### Оставьте нужную историю — не рискуя оригиналом

Ретенция работает по правилу GFS, например `7d4w12my` (по версии за каждый из последних 7 дней, 4 недель, 12 месяцев и за каждый год) или просто `10last`. **«Архив → Ретенция версий»** сначала делает сухой прогон `repack -test`: показывает, какие версии останутся, и ничего не записывает. Только после подтверждения Rizpaq пишет новый архив во временный файл, читает его, проверяет и затем заменяет оригинал. С 3.8.0 движок проверяет весь архив перед записью, поэтому повреждённый исходник не даёт «очищенной» копии. Если что-то пошло не так — исходник остаётся нетронутым.

### ⏱ Бэкапы, которые реально запускаются сами

В **профиле «Бэкап»** план — это дерево *работ* (что архивируем: источники, назначение, пароль, маски) и *заданий* (как и когда: сжатие, хэш, проверка, VSS, расписание). У одной работы может быть ежедневное задание с полной проверкой, ежемесячное без сжатия и еженедельное на флешку.

Планируется задание одной кнопкой прямо из дерева. Дальше Планировщик Windows запускает его **тихо**: без окна, без консоли, без всплывающих сообщений. Весь план лежит в одном переносном файле `tasks.rzp` — скопировали на другой компьютер, и план поехал вместе с ним.

Запуски, где нечего менять, пропускаются — и в непрерывном расписании (1–60 минут), и в обычном ежедневном/еженедельном/ежемесячном. Ни лишних версий, ни шума.

### Доказательство, а не надежда

Бэкап, который вы ни разу не восстанавливали, — это не бэкап, а желание. Rizpaq предлагает **семь режимов проверки** — от быстрого прохода по блокам до параноидального, который распаковывает всё и сверяет каждый хэш, — плюс проверку PAR2 и предпрогон, показывающий, что изменит новый бэкап, ещё до записи.

**«Архив → Проверить всё…»** проходит по каталогу архивов и проверяет их один за другим в одном окне: размер, давность последней копии, состояние PAR2, результат проверки и объяснение каждого сбоя словами самого движка. Весь результат выгружается в HTML-отчёт.

**Проба восстановления** достаёт случайный файл и сверяет его SHA-256 с оригиналом — прямое доказательство, что бэкап восстанавливается. Результаты пишутся в лог задания и видны в дереве; повреждённый архив — это ошибка с названой причиной, а не зелёное «OK».

Предупреждение — не ошибка. Когда движок возвращает код 1 — занятый файл пропущен, папку не удалось прочитать или проверка завершилась с предупреждениями, — задание остаётся успешным; предупреждение видно в диалоге результата, отчёте и логе. Проверка архива считается проваленной только при настоящей ошибке (код 2).

### Ничего не падает молча — и успех тоже видно

Задание, которое ни о чём не сообщает, неотличимо от задания, которое никогда не запускалось. Rizpaq показывает каждый исход, не надоедая:

- **В дереве** — последний запуск, статус и результат в каждой строке задания. «Занято», когда архив держит другое задание; «Ошибка» с названной причиной; наведение мыши объясняет подробности без открытия лога.
- **На дашборде** — одна страница только для чтения по всем работам и заданиям: плитки со счётчиками, кольцо статусов, шкала PAR2, тренд запусков за 30 дней, карточка **«Требуют внимания»**, карточки запусков и таблица с фильтрами (все / OK / ошибки / занято / не запускалось / нет PAR2 / проблемы). Рядом — размер архива, число файлов в индексе, график роста и прогноз заполнения диска. Кнопка **«Экспорт отчёта»** сохраняет всю сводку в отдельный HTML-файл — оставьте его или распечатайте в PDF; Rizpaq никуда его не отправляет.
- **В кармане** — уведомления в Telegram: выключены, только ошибки или все результаты; приходят и после ручных, и после плановых запусков. Неудачная отправка не делает успешное задание ошибкой — причина пишется в `rizpaq_notify.log`.
- **В почте** — письма от самого zpaqfranz с полным логом после заданий бэкапа и проверки; с PAR2 — одно письмо после всех этапов. Ежедневный дайджест проблем ловит тихие задания, устаревший набор PAR2, мало места и пропавшие источники; задача-сторож отправляет его, даже если Rizpaq никогда не открывают.
- **На экране** — небольшая панель «идёт операция» появляется через 400 мс на долгой операции, с кнопкой «Отмена»; единое окно прогресса показывает процент, файлы, папки, размер, скорость, прошедшее время, остаток и живой лог.
- **При старте** — дайджест того, что случилось с прошлого закрытия: бэкапы и проверки, OK / ошибки / занято и последняя ошибка.

### Пароли не попадают в логи

Ключ передаётся движку через переменные окружения (`FRANZKEY`, `FRANZFRANZEN`), а не в командной строке, и в каждой записанной команде пароли маскируются. (Для `-key2` переменной окружения у движка нет, поэтому новый пароль при смене пароля остаётся аргументом.) Если зашифрованный архив открыт без ключа, Rizpaq спрашивает его — три попытки подряд, «Отмена» попытку не тратит — а затем показывает ответ самого движка вместо бесконечного цикла. В лог пишется только номер попытки и длина пароля, никогда сам пароль.

Сохранённые ключи и токены лежат в одном хранилище `secrets.dat`, зашифрованном через Windows DPAPI, а не в `tasks.rzp`. Смена пароля записывает отдельный перешифрованный файл и сохраняет новый ключ только после того, как он встал на место; когда задание запускает Rust-раннер, он берёт и кладёт ключи в то же хранилище. Забытый пароль восстановить никак нельзя — диалог прямо об этом говорит. Храните его отдельно от архива.

### Архив можно смонтировать, а не распаковывать

**«Архив → Монтировать»** (новое в 3.3.x) открывает `.zpaq` только для чтения через WinFsp — папкой или буквой диска. Последняя версия, все версии (`VER00000000…`), конкретная версия/дата или диапазон; пароль поддерживается.

Папка работает у любого пользователя; буква диска требует учётной записи администратора. По умолчанию монтирование снимается при закрытии Rizpaq — отключите автоматическое размонтирование, чтобы оставить. Если WinFsp не установлен, диалог скачает проверенный установщик (SHA-256 + UAC). WinFsp не входит в поставку — отдельная лицензия.

### Одна программа и для ZIP, 7z, RAR

Смотрите их как обычные папки, распаковывайте файл или всё сразу — и конвертируйте в ZPAQ одним кликом. Старый RAR, набитый дублями, превращается в дедуплицированный версионный архив, обычно заметно меньше и готовый к инкрементальному обновлению.

### Найдите файл — в этом архиве или во всех сразу

В открытом архиве **Ctrl+F** ищет по именам и путям с масками `*` и `?` и показывает счётчик совпадений в реальном времени. Никаких выгрузок и консоли — просто введите запрос.

Нужно искать по всему компьютеру? **«Архив → Поиск по всем архивам»** (**Ctrl+Shift+F**) просматривает локальный индекс всех известных Rizpaq архивов: обычный текст или маска, в результатах — архив, путь, размер, версия и дата. Двойной клик по строке открывает архив, где лежит файл. Работает даже когда ни один архив не открыт.

Индекс заполняется сам — когда вы открываете архив или когда его создаёт задание по расписанию. Чтобы прочесать диски, откройте **«Архив → Все архивы на компьютере…»**, добавьте папки и нажмите **«Сканировать»** — Rizpaq найдёт все `.zpaq` (многотомники — одной строкой), прочитает их листинги и сделает файлы доступными для поиска. Уже проиндексированные архивы пропускаются, поэтому повторное сканирование быстро; список папок и каталог переживают сброс кэша.

---

## Два профиля, одна программа

Один и тот же движок, языки, темы, пароли и планировщик — меняется только главная панель.

| **«Архиватор»** | **«Бэкап»** |
|---|---|
| Дерево дисков, таблица содержимого, хлебные крошки. Бросил папку — получил архив. Двойной клик — получил файл. Поиск, фильтры по версиям, распаковка, сравнение, конвертация. | Двухуровневое дерево работ и заданий. У работы — размер архива, у задания — следующий запуск, последний запуск и статус. Запуск, правка и планирование прямо из строки. |

Переключение мгновенное — верхней полосой или через **Настройки → Профиль**. Ничего не теряется.

---

## Что внутри

**Создание** — диалог на трёх вкладках, m0–m6 и уровни/пресеты zstd (`fast`, `m8l`, `good`, `m7`, `xl`), отсортированные по степени сжатия с подсказками по скорости, или визуальный конструктор `-method` с живым предпросмотром, выбор хэша, маски, шифрование, многотомность или управляемые backup-наборы, SFX, VSS для заблокированных файлов, потоки (`-tN`) и приоритет ниже обычного или низкий, вторая копия со сверкой и проверка после записи.

**Работа с архивами** — мгновенное повторное открытие через локальный кэш; восстановление файла, папки, на дату или всех версий; диапазоны версий и безопасная ретенция GFS; сравнение версий; **Ctrl+F** внутри архива и **Ctrl+Shift+F** по **всем** архивам; каталог, который находит `.zpaq` в ваших папках и питает индекс поиска.

**Защита** — наборы PAR2 против битых секторов, семь режимов проверки с отделением предупреждений от ошибок, **«Проверить всё…»** по всему каталогу с HTML-отчётом, задания проверки по расписанию и дашборд с плитками, графиками, карточками запусков, таблицей с фильтрами и экспортом в HTML.

**Автоматизация** — тихие задания по расписанию, непрерывный бэкап, пропуск запуска без изменений, безопасный ремонт после оборванной архивации, синхронизация с Планировщиком, управление логом задания (кратко, полно — полный журнал движка рядом с архивом с метками времени, маской секретов и последними 10 МиБ — или выкл), потоки и приоритет и Rust-раннер, чтобы задания работали так же, как ручной запуск.

**Информация** — дашборд защиты, уведомления в Telegram и письма от самого zpaqfranz, ежедневный дайджест проблем с задачей-сторожем, дайджест при старте, отчёт о дедупликации, график роста за 30 дней с прогнозом заполнения диска и живые показатели процессора, памяти и диска.

**Интеграция** — контекстное меню для `.zpaq`/`.zip`/`.7z`/`.rar`, drag & drop в обе стороны, ассоциации без прав администратора, офлайн-справочник команд, автообновление и portable-режим (`portable.txt`).

---

## Быстрый старт

1. Скачайте последний релиз и распакуйте куда угодно.
2. Запустите `Rizpaq.exe` — устанавливать ничего не нужно.
3. **Первый архив за 30 секунд:** бросьте папку в окно, нажмите ОК.
4. **Первое задание по расписанию за минуту:** профиль «Бэкап», создайте работу, «Запланировать…» → «Ежедневно в 02:00». Работа, задание и задача Планировщика появятся сразу.
5. **Защитите архив:** правый клик → «Создать набор PAR2…», затем «Проверить набор PAR2…».

---

## Требования и языки

- Windows 10 или 11. Никаких внешних зависимостей.
- Языки интерфейса: English, Русский, Italiano, Deutsch, Français, Español, 中文, Português (Brasil), 日本語, Polski, Türkçe, 한국어. Свой язык добавляется файлом `locales/<код>.json` без пересборки.
- Portable-режим: создайте пустой `portable.txt` рядом с `Rizpaq.exe` — настройки, пароли, задачи и языки поедут вместе с программой.
- Обновления: тихая проверка раз в сутки по HTTPS-манифесту, загрузка с проверкой SHA-256, установка в один клик с сохранением настроек и откатом при ошибке.
