# Как получить скриншоты для презентации MusicHub

Это инструкция для самостоятельного запуска. Команды ниже показывают, что выполнить и какой результат проверить. Ожидаемые ответы не являются результатами вашего запуска. Если получается ошибка, сохраните её и разберитесь в причине до подписи «работает».

Текущая презентация — заготовка. Оформленные фрагменты журналов не заменяют ваши скриншоты терминала или браузера. Замените ими иллюстрации демонстрационных слайдов. Старые даты, значения времени, p95 и заявления об успешных проверках нужно заменить результатами вашего прогона либо убрать.

## 1. Как снимать и в каком порядке работать

1. Выполните подготовку и обычные сценарии этапов 2–4.
2. Проверьте отказ RabbitMQ и верните остановленный узел.
3. Сделайте backup/restore и измерения.
4. **Переключение PostgreSQL выполните последним.** После promotion меняется рабочий Primary. Обычный запуск проекта после этого намеренно блокируется.

Для снимка используйте `Win + Shift + S`. В кадре должны быть команда, её полный существенный ответ и название компонента. Для браузера оставьте видимым адрес. Записывайте фактические дату и время. Крупный шрифт терминала лучше мелкого снимка всего рабочего стола.

Сохраняйте PNG в `docs/screenshots`, например `02-hello.png`. Если вывод длинный, делайте несколько снимков с перекрывающимися строками. Полный вывод дополнительно сохраняйте в текстовый файл. Не выдавайте обрезанный фрагмент за «все правила».

Не снимайте открытый `.env`, значения токенов, вывод переменных с паролями и полный `docker compose config`: последний подставляет секреты. Для проверки конфигурации ниже используется `config --quiet`.

### Подготовка PowerShell

Откройте PowerShell **в каталоге проекта**, где находятся `compose.yaml` и папка `scripts`. Если проект уже запускался, используйте прежний каталог и прежний `.env`. При переносе в новый каталог сначала перенесите в него прежний `.env`: новые пароли не подходят к существующим volumes.

Запустите режим HA, чтобы позже были доступны Standby и три RabbitMQ:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/start-desktop.ps1 -Mode HA
```

Если скрипт пишет, что уже настроен `DB_HOST=standby`, не возвращайте его на `postgres`. Для такого состояния есть [failover.md](failover.md). Эта инструкция предполагает исходное состояние: действующий Primary — `postgres`, `standby` находится в recovery.

В этом же окне задайте сокращение для команд Compose. Оно всегда учитывает оба файла:

```powershell
$taskDockerCommand = Get-Command docker -ErrorAction SilentlyContinue
if ($taskDockerCommand) {
    $taskDocker = $taskDockerCommand.Source
} else {
    $taskDocker = Join-Path $env:LOCALAPPDATA 'Programs/DockerDesktop/resources/bin/docker.exe'
}
if (-not (Test-Path -LiteralPath $taskDocker)) { throw 'Docker CLI не найден' }
function dc { & $taskDocker compose -f compose.yaml -f compose.ha.yaml @args }

$baseUrl = 'http://localhost:8080'
$tag = Get-Date -Format 'yyyyMMdd-HHmmss'
New-Item -ItemType Directory -Force -Path docs/screenshots | Out-Null
```

Следующие переменные нужны для запросов к каталогу. Блок читает токен, но не выводит его:

```powershell
$tokenLine = Get-Content -LiteralPath .env |
    Where-Object { $_ -match '^ADMIN_TOKEN=' } | Select-Object -First 1
if (-not $tokenLine) { throw 'В .env отсутствует ADMIN_TOKEN' }
$adminHeaders = @{ 'X-Admin-Token' = $tokenLine.Substring(12) }
Remove-Variable tokenLine
```

Не вводите `$adminHeaders` отдельно для просмотра: это выведет токен. Все последующие блоки выполняйте в этом же окне, чтобы сохранить переменные. При ошибке предыдущей команды не переходите к зависимому шагу.

## 2. Этап 2: запуск, hello и отдельные сервисы

### 2.1. Ответ hello-world

```powershell
curl.exe -i "$baseUrl/api/catalog/hello"
```

**Проверить:** HTTP 200 и JSON с `message: Hello, MusicHub!`, `service: catalog`.

**Снять:** команду и ответ целиком. Файл `02-hello.png`, слайд 3. Это отдельный hello endpoint. `/health` пригодится позже: он дополнительно проверяет БД.

### 2.2–2.4. Frontend, API, отдельные действия и зависимости

```powershell
dc config --quiet
"Compose exit code: $LASTEXITCODE"
dc ps
Get-Item compose.yaml, compose.ha.yaml | Select-Object Name, Length
```

**Проверить:** код проверки конфигурации 0. В списке должны быть отдельные `frontend`, `gateway`, `catalog`, `playlist`, `publisher`, `worker`, а также `postgres`, `standby`, `redis`, `rabbit1`, `rabbit2`, `rabbit3`. Для компонентов с healthcheck дождитесь `healthy`. `running` показывает процесс, но само по себе не доказывает работу функции.

Откройте `http://localhost:8080`. Создайте плейлист через интерфейс, убедитесь, что он появился. Для управления каталогом потребуется токен из `.env`, его не включайте в снимок.

**Снять:**

- `03-containers.png`: `dc ps` с именами и состояниями всех компонентов, слайд 4.
- `04-compose.png`: редактор с `compose.yaml`, где видны разные сервисы, и терминал с успешным `config --quiet`, справочный слайд 23.
- `01-interface.png`: интерфейс с адресом браузера, на слайд с описанием проекта либо отдельный дополнительный слайд.

**Объяснение:** Frontend отображает данные, API обрабатывают HTTP, Publisher и Worker выполняют фоновые действия. Compose описывает запуск этих процессов и инфраструктуры.

## 3. Этап 3: SQL, Redis и сообщения

### 3.1. INSERT, SELECT, UPDATE, DELETE через API

Создайте отдельную запись для проверки CRUD:

```powershell
$trackData = @{ title="Defense-$tag"; artist='MusicHub'; genre='Electronic'; duration_seconds=120 }
$created = Invoke-WebRequest -UseBasicParsing -Method Post `
    -Uri "$baseUrl/api/catalog/tracks" -Headers $adminHeaders `
    -ContentType 'application/json' -Body ($trackData | ConvertTo-Json -Compress)
$created.StatusCode
$created.Content
$trackId = ($created.Content | ConvertFrom-Json).id
curl.exe -i "$baseUrl/api/catalog/tracks/$trackId"
dc exec -T postgres psql -U postgres -d musichub -c "SELECT * FROM catalog.tracks WHERE id=$trackId;"
```

**Проверить:** POST 201, GET 200, SQL возвращает ту же запись и ID.

Измените запись:

```powershell
$trackData.duration_seconds = 180
$updated = Invoke-WebRequest -UseBasicParsing -Method Put `
    -Uri "$baseUrl/api/catalog/tracks/$trackId" -Headers $adminHeaders `
    -ContentType 'application/json' -Body ($trackData | ConvertTo-Json -Compress)
$updated.StatusCode
$updated.Content
dc exec -T postgres psql -U postgres -d musichub -c "SELECT id,title,duration_seconds FROM catalog.tracks WHERE id=$trackId;"
```

**Проверить:** PUT 200 и `duration_seconds=180` в БД.

Удалите только созданную запись:

```powershell
$deleted = Invoke-WebRequest -UseBasicParsing -Method Delete `
    -Uri "$baseUrl/api/catalog/tracks/$trackId" -Headers $adminHeaders
$deleted.StatusCode
curl.exe -i "$baseUrl/api/catalog/tracks/$trackId"
dc exec -T postgres psql -U postgres -d musichub -c "SELECT * FROM catalog.tracks WHERE id=$trackId;"
```

**Проверить:** DELETE 204, повторный GET 404, SQL показывает 0 строк. 404 здесь является ожидаемым результатом удаления.

**Снять:** `05-crud-create-read.png`, `06-crud-update.png`, `07-crud-delete.png`. На слайде 5 можно разместить несколько читаемых фрагментов или разделить его на дополнительные слайды. Покажите SQL вместе с HTTP: так видно, что меняется именно PostgreSQL.

### 3.2. SQL-файл создания схемы

Откройте `infrastructure/postgres/schema.sql` в редакторе. Найдите `CREATE SCHEMA`, `CREATE TABLE`, первичные ключи, ограничения и `GRANT`.

```powershell
dc exec -T postgres psql -U postgres -d musichub -c "SELECT schemaname,tablename FROM pg_tables WHERE schemaname IN ('catalog','playlist','statistics') ORDER BY schemaname,tablename;"
```

**Проверить:** шесть таблиц: `catalog.tracks`, `playlist.playlists`, `playlist.playlist_tracks`, `playlist.outbox`, `statistics.processed_events`, `statistics.track_stats`.

**Снять:** `08-sql-schema.png`: SQL-файл и фактический список таблиц, слайд 6. Не запускайте файл повторно поверх существующей БД: он используется при первоначальном создании.

### 3.3. Запись и чтение Redis

Создайте новый трек, который далее понадобится для сообщений:

```powershell
$demoData = @{ title="Queue-$tag"; artist='MusicHub'; genre='Electronic'; duration_seconds=150 }
$demoTrack = Invoke-RestMethod -Method Post -Uri "$baseUrl/api/catalog/tracks" `
    -Headers $adminHeaders -ContentType 'application/json' -Body ($demoData | ConvertTo-Json -Compress)
$demoTrackId = $demoTrack.id
$queryValue = $demoData.title
$encodedQuery = [Uri]::EscapeDataString($queryValue)
curl.exe -i "$baseUrl/api/catalog/tracks?q=$encodedQuery"
curl.exe -i "$baseUrl/api/catalog/tracks?q=$encodedQuery"
```

**Проверить:** первый запрос возвращает `X-Cache: MISS`, второй — `X-Cache: HIT`. Выполните их подряд в течение 30 секунд. При HIT первый запрос кто-то уже успел выполнить. При BYPASS Redis недоступен: это не доказательство работающего кэша.

Чтобы показать содержимое именно этого ключа, вычислите его по тому же правилу, что в Catalog:

```powershell
$keyVersion = (dc exec -T redis sh -c 'REDISCLI_AUTH="$REDIS_PASSWORD" redis-cli GET catalog:version' | Out-String).Trim()
if (-not $keyVersion) { $keyVersion = 'initial' }
$hasher = [Security.Cryptography.SHA256]::Create()
try {
    $queryHash = [BitConverter]::ToString($hasher.ComputeHash([Text.Encoding]::UTF8.GetBytes($queryValue))).Replace('-','').ToLowerInvariant()
} finally { $hasher.Dispose() }
$cacheKey = "catalog:${keyVersion}:$queryHash"
$cacheKey
dc exec -T redis sh -c 'REDISCLI_AUTH="$REDIS_PASSWORD" redis-cli GET "$1"' _ $cacheKey
dc exec -T redis sh -c 'REDISCLI_AUTH="$REDIS_PASSWORD" redis-cli TTL "$1"' _ $cacheKey
```

Сделайте это до истечения TTL. Если ключ исчез, повторите два HTTP-запроса и затем GET/TTL. Положительный TTL не больше 30 и JSON трека показывают сохранённую копию. `-2` означает, что ключа уже нет. Пароль читается внутри контейнера и не выводится.

**Снять:** `09-cache-miss-hit.png` и `10-cache-get-ttl.png`, слайд 7.

**Объяснение:** при MISS API читает PostgreSQL и пишет Redis, при HIT читает Redis. PostgreSQL остаётся источником данных.

### 3.4. Публикация и потребление RabbitMQ

Создайте отдельный плейлист и временно остановите только потребителя:

```powershell
$demoPlaylist = Invoke-RestMethod -Method Post -Uri "$baseUrl/api/playlists/playlists" `
    -ContentType 'application/json' -Body (@{name="Queue-$tag"} | ConvertTo-Json -Compress)
$demoPlaylistId = $demoPlaylist.id
dc stop worker
Invoke-RestMethod -Method Post -Uri "$baseUrl/api/playlists/playlists/$demoPlaylistId/tracks/$demoTrackId"
dc exec -T rabbit1 rabbitmqctl list_queues name type messages_ready messages_unacknowledged consumers
dc exec -T postgres psql -U postgres -d musichub -c "SELECT event_id,payload,published_at FROM playlist.outbox WHERE (payload->>'playlist_id')::bigint=$demoPlaylistId;"
```

**Проверить:** Publisher продолжает работать. После небольшой задержки у события заполнен `published_at`, очередь `musichub.events` содержит необработанное сообщение, потребителей 0. Счётчик `messages_ready` может быть больше 1 из-за других событий. Если он ещё 0, повторите просмотр очереди и проверьте логи Publisher.

```powershell
dc start worker
dc exec -T rabbit1 rabbitmqctl list_queues name messages_ready messages_unacknowledged consumers
dc logs --tail 25 publisher worker
dc exec -T postgres psql -U postgres -d musichub -c "SELECT o.event_id,o.published_at,p.processed_at FROM playlist.outbox o LEFT JOIN statistics.processed_events p USING(event_id) WHERE (o.payload->>'playlist_id')::bigint=$demoPlaylistId;"
dc exec -T postgres psql -U postgres -d musichub -c "SELECT * FROM statistics.track_stats WHERE track_id=$demoTrackId;"
```

Дождитесь обработки, при необходимости повторите просмотр. **Проверить:** очередь опустела, потребитель появился, у того же `event_id` заполнен `processed_at`, для нового трека `additions=1`. Обновите статистику в интерфейсе.

**Снять:** `11-queue-before-consume.png` и `12-queue-after-consume.png`, слайд 8. Одного HTTP 201 при добавлении недостаточно: нужен результат потребления.

## 4. Этап 4: сегменты и firewall

### 4.1. Все используемые сети

```powershell
$networkIds = @(& $taskDocker network ls --filter label=com.docker.compose.project=musichub -q)
& $taskDocker network inspect $networkIds --format '{{.Name}} internal={{.Internal}} {{range .IPAM.Config}}subnet={{.Subnet}}{{end}}'
```

**Проверить:** `ingress`, `edge`, `api`, `db`, `cache`, `mq`, подсети `172.30.60.0/24`–`172.30.65.0/24`. У внутренних сетей `internal=true`, у ingress — false. Сопоставьте вывод с разделом `networks` Compose.

**Снять:** `13-network-segments.png`, слайды 9 и 24. Объясните назначение каждой сети. Наличие шести сетей само по себе не показывает работу запрещающих правил.

### 4.2–4.3. Контроль соединений и полный список правил

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/firewall-desktop.ps1 apply
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/firewall-desktop.ps1 show
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/firewall-desktop.ps1 dump |
    Tee-Object -FilePath docs/screenshots/firewall-full.txt
```

**Проверить:** переход из `DOCKER-USER` в `MUSICHUB_LAB`, разрешения `ACCEPT` нужных IP/портов и запрещающие `REJECT`. Это правила Linux Docker Engine внутри WSL 2, а не Windows Firewall.

**Снять:** `14-firewall-policy.png` и последовательность `15-firewall-full-01.png`, `15-firewall-full-02.png` и т. д. Слайды 16–22 текущей заготовки отведены под полный вывод, но число страниц выбирайте по вашему выводу. Не копируйте прежнее число строк или прежние счётчики. Если wrapper завершился ошибкой, правила ещё не продемонстрированы.

### 4.4. Разрешённый и запрещённый трафик

```powershell
curl.exe -i "$baseUrl/api/catalog/health"
dc exec -T catalog python -c "import socket; socket.create_connection(('172.30.61.30',8000),2)"
"Denied connection exit code: $LASTEXITCODE"
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/firewall-desktop.ps1 show
```

**Проверить:** запрос через Gateway проходит с 200. Прямое соединение Catalog с Playlist на `172.30.61.30:8000` завершается ошибкой и ненулевым кодом. Обратное направление Playlist → Catalog разрешено, оно нужно приложению. Счётчики правил помогают связать результат с firewall.

**Снять:** `16-allow-deny.png`, слайд 10. Ошибка произвольного несуществующего адреса не доказывает работу firewall: здесь выбран существующий Playlist.

### 4.5. Запрет легитимной связи и восстановление

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/firewall-desktop.ps1 break
curl.exe -i "$baseUrl/api/catalog/health"
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/firewall-desktop.ps1 dump |
    Tee-Object -FilePath docs/screenshots/firewall-broken.txt
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/firewall-desktop.ps1 repair
curl.exe -i "$baseUrl/api/catalog/health"
```

**Проверить:** `break` добавляет запрет Gateway → Catalog. Ожидается ошибка Gateway, обычно 502. После `repair` нужен 200. Зафиксируйте фактический ответ. Если запрос всё ещё проходит, разберите правила и маршрут, не подписывайте снимок как успешную блокировку.

**Снять:** `17-break-repair.png`, слайд 10. Завершите этот сценарий выполнением `repair`, прежде чем продолжать.

## 5. Этап 5: отказоустойчивость и восстановление

Эти шаги намеренно нарушают работу отдельных компонентов. Выполняйте их на данных, которые можете восстановить. Не запускайте одновременно другие команды остановки/старта проекта. У PostgreSQL после promotion нельзя просто включить старый Primary.

### 5.2. Сначала отказ текущего лидера RabbitMQ

Посмотрите состав кластера и реплики именно рабочей очереди:

```powershell
dc exec -T rabbit1 rabbitmqctl cluster_status
dc exec -T rabbit1 rabbitmq-queues quorum_status --vhost / musichub.events
```

**Проверить:** очередь имеет три участника, среди них один leader и два follower. Три работающих контейнера без трёх членов очереди не подтверждают её HA.

Прочитайте, какой узел сейчас leader. Затем вручную задайте имя соответствующего сервиса. Ниже `rabbit3` — **пример, замените его фактическим лидером**:

```powershell
$failedBroker = 'rabbit3'
if ($failedBroker -notin @('rabbit1','rabbit2','rabbit3')) { throw 'Неверное имя сервиса' }
$survivingBroker = @('rabbit1','rabbit2','rabbit3') | Where-Object { $_ -ne $failedBroker } | Select-Object -First 1
$failedBrokerId = (dc ps -q $failedBroker | Out-String).Trim()
if (-not $failedBrokerId) { throw 'Контейнер выбранного брокера не найден' }
& $taskDocker update --restart=no $failedBrokerId
dc kill -s SIGKILL $failedBroker
& $taskDocker inspect $failedBrokerId --format '{{.Name}} {{.State.Status}} running={{.State.Running}}'
dc exec -T $survivingBroker rabbitmq-queues quorum_status --vhost / musichub.events
```

**Проверить:** выбранный лидер остановлен и не запустился автоматически, один из оставшихся узлов стал leader. У прежнего узла в отчёте может сохраняться строка, но она не должна означать работающего лидера.

Проверьте новую операцию, пока отказавший узел выключен. Создайте новый плейлист, чтобы не получить 409 от повторного добавления в старый:

```powershell
$haPlaylist = Invoke-RestMethod -Method Post -Uri "$baseUrl/api/playlists/playlists" `
    -ContentType 'application/json' -Body (@{name="Broker-failure-$tag"} | ConvertTo-Json -Compress)
Invoke-RestMethod -Method Post -Uri "$baseUrl/api/playlists/playlists/$($haPlaylist.id)/tracks/$demoTrackId"
dc exec -T postgres psql -U postgres -d musichub -c "SELECT o.event_id,o.published_at,p.processed_at FROM playlist.outbox o LEFT JOIN statistics.processed_events p USING(event_id) WHERE (o.payload->>'playlist_id')::bigint=$($haPlaylist.id);"
dc logs --tail 25 publisher worker
```

Повторяйте SELECT, пока не появятся `published_at` и `processed_at`. Сравните статистику с предыдущим значением: добавление этого трека в новый плейлист должно дать ещё +1. Один успешный HTTP-ответ без обработки события недостаточен.

Верните брокер и проверьте его присоединение:

```powershell
dc up -d --no-deps --wait $failedBroker
$returnedBrokerId = (dc ps -q $failedBroker | Out-String).Trim()
& $taskDocker update --restart=unless-stopped $returnedBrokerId
dc exec -T $survivingBroker rabbitmq-queues quorum_status --vhost / musichub.events
```

**Снять:** `18-rabbit-before.png`, `19-rabbit-failure.png`, `20-rabbit-event-processed.png`, при необходимости отдельный снимок вернувшегося узла. Слайды 12 и 27. Подпишите собственные имена лидеров до/после, не прежние `rabbit3`/`rabbit1` из заготовки. Объяснение: большинство 2 из 3 позволяет пережить отказ одного участника.

### 5.3. Backup и восстановление в отдельную БД

До переключения PostgreSQL действующий Primary должен быть `postgres`. Нужен Python 3.12. При необходимости подготовьте окружение:

```powershell
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt
```

Для вспомогательных Python-скриптов добавьте каталог Docker CLI в PATH текущего окна:

```powershell
$env:PATH = (Split-Path -Parent $taskDocker) + ';' + $env:PATH
$backupPath = "backups/defense-$tag.dump"
dc stop gateway catalog playlist publisher worker
.venv/Scripts/python.exe scripts/backup.py backup $backupPath --ha
Get-Item -LiteralPath $backupPath | Select-Object Name, Length
.venv/Scripts/python.exe scripts/backup.py verify $backupPath --ha
```

**Проверить:** `backup` завершился успешно и создал непустой dump. `verify` действительно выполняет `createdb` и `pg_restore` в новой БД `restore_check_...`, затем сравнивает все шесть таблиц. В JSON у каждой таблицы должно быть `equal: true`, в конце `passed: true`. Разные данные после восстановления — ошибка, её нельзя заменять подписью об успешном restore.

Здесь писатели остановлены на время создания и сравнения снимка. Рабочая БД не перезаписывается. Скрипт оставляет восстановленную БД для осмотра.

```powershell
dc start catalog playlist publisher worker gateway
curl.exe -i "$baseUrl/api/catalog/health"
```

**Снять:** `21-backup-created.png`, `22-restore-verified.png`, слайд 13. Укажите своё имя файла, размер и фактический результат сравнения. Резервная копия на том же диске не защищает от потери самого диска.

### 5.3. Метрики и параметры обслуживания

```powershell
curl.exe "$baseUrl/api/catalog/metrics"
.venv/Scripts/python.exe scripts/probe.py --count 100 --interval 0.2 --output docs/screenshots/probe.csv
```

**Снять:** `23-metrics-probe.png`, слайд 14. Из своего вывода перенесите число запросов, число успешных и p95, единицы — миллисекунды. Если есть ошибки, они входят в долю успешных запросов. p95 скрипт считает только для успешных.

На слайде отдельно обозначьте **проектные цели** из `service-objectives.md`, а отдельно — **измерения этого короткого прогона**. Например, 99% за 30 дней остаётся целью. Сто запросов не измеряют 30-дневную доступность и MTBF.

- SLI — фактический показатель, например доля успешных запросов за выбранное окно.
- SLO — целевое значение SLI и окно оценки.
- MTTR — среднее время восстановления по нескольким инцидентам. Один опыт даёт время конкретного восстановления.
- MTBF — средняя наработка между отказами. Нужны длительное наблюдение и журнал отказов.
- RPO — допустимая потеря данных по времени. Проверяется по контрольным записям и отставанию реплики.
- RTO — целевой предел времени восстановления. Сравните с ним собственный опыт переключения.

### 5.1. Последним: аварийный отказ PostgreSQL Primary

#### До аварии

```powershell
dc exec -T postgres psql -U postgres -d musichub -c "SELECT application_name,state,sync_state FROM pg_stat_replication;"
dc exec -T standby psql -U postgres -d musichub -c "SELECT pg_is_in_recovery();"
```

**Проверить:** на Primary есть `streaming`, на Standby `pg_is_in_recovery()=t`. Репликация асинхронная, что должно быть видно в `sync_state`.

Создайте контрольную запись и дождитесь её на Standby:

```powershell
$markerData = @{ title="Before-failover-$tag"; artist='MusicHub'; genre='Electronic'; duration_seconds=90 }
$marker = Invoke-RestMethod -Method Post -Uri "$baseUrl/api/catalog/tracks" `
    -Headers $adminHeaders -ContentType 'application/json' -Body ($markerData | ConvertTo-Json -Compress)
dc exec -T standby psql -U postgres -d musichub -c "SELECT id,title FROM catalog.tracks WHERE id=$($marker.id);"
```

Не продолжайте, пока запись не появилась на реплике. Её наличие после сбоя доказывает сохранение именно этой записи. Оно не доказывает универсальный RPO=0.

#### Авария и подтверждение остановки

```powershell
$primaryId = (dc ps -q postgres | Out-String).Trim()
if (-not $primaryId) { throw 'Primary не найден' }
& $taskDocker update --restart=no $primaryId
if ($LASTEXITCODE -ne 0) { throw 'Не удалось отключить автоматический рестарт Primary' }
$recoveryClock = [Diagnostics.Stopwatch]::StartNew()
dc kill -s SIGKILL postgres
$primaryState = (& $taskDocker inspect $primaryId --format '{{.State.Status}} {{.State.Running}}' | Out-String).Trim()
$primaryState
if ($primaryState -ne 'exited false') { throw 'Primary не подтверждён как остановленный. Promotion запрещён' }
curl.exe -i "$baseUrl/api/catalog/health"
```

**Проверить:** старый Primary имеет `exited false`. Запрос к зависимому от БД endpoint выдаёт ошибку, обычно 503 либо 502. Сохраните собственный ответ. Hello может продолжать возвращать 200, поскольку не читает БД.

#### Promotion и переключение приложений

Только после подтверждённой остановки старого Primary:

```powershell
dc exec -T standby pg_ctl -D /var/lib/postgresql/data -w promote
if ($LASTEXITCODE -ne 0) { throw 'Promotion завершился ошибкой' }
dc exec -T standby psql -U postgres -d musichub -c "SELECT pg_is_in_recovery();"
```

**Проверить:** теперь recovery = `f`. Измените только адрес БД в `.env`, сохранив остальные настройки:

```powershell
$envFilePath = (Resolve-Path -LiteralPath .env).Path
$envFileText = [IO.File]::ReadAllText($envFilePath)
if ($envFileText -notmatch '(?m)^DB_HOST=postgres\r?$') { throw 'Неожиданное исходное значение DB_HOST' }
$envFileText = [regex]::Replace($envFileText, '(?m)^DB_HOST=postgres\r?$', 'DB_HOST=standby')
[IO.File]::WriteAllText($envFilePath, $envFileText, [Text.UTF8Encoding]::new($false))
$env:DB_HOST = 'standby'
dc up -d --no-deps --force-recreate --wait catalog playlist publisher worker
if ($LASTEXITCODE -ne 0) { throw 'Пересоздание приложений завершилось ошибкой' }
curl.exe -i "$baseUrl/api/catalog/health"
```

**Проверить:** health вернулся к 200. Затем обязательно проверьте новую запись:

```powershell
$afterData = @{ title="After-failover-$tag"; artist='MusicHub'; genre='Electronic'; duration_seconds=95 }
$afterWrite = Invoke-WebRequest -UseBasicParsing -Method Post -Uri "$baseUrl/api/catalog/tracks" `
    -Headers $adminHeaders -ContentType 'application/json' -Body ($afterData | ConvertTo-Json -Compress)
$recoveryClock.Stop()
$afterWrite.StatusCode
$afterWrite.Content
"Seconds until successful write: $($recoveryClock.Elapsed.TotalSeconds)"
$afterId = ($afterWrite.Content | ConvertFrom-Json).id
dc exec -T standby psql -U postgres -d musichub -c "SELECT id,title FROM catalog.tracks WHERE id IN ($($marker.id),$afterId) ORDER BY id;"
& $taskDocker inspect $primaryId --format '{{.Name}} {{.State.Status}} running={{.State.Running}}'
```

**Проверить:** POST 201, обе записи видны на новом Primary, старый остаётся выключенным. Замер включает вашу диагностику, ввод команд и съёмку, если вы делали её между шагами. Подпишите это как время данного ручного опыта до успешной записи, не как MTTR системы.

**Снять:** `24-postgres-before.png`, `25-postgres-failure.png`, `26-postgres-promoted.png`, `27-postgres-write-after.png`. Слайды 11, 25–26, при необходимости добавьте ещё один.

После этого **не запускайте `postgres` и обычный `start-desktop.ps1`**, не меняйте адрес обратно. Старый узел нужно синхронизировать с новым через новую базовую копию либо `pg_rewind`. Продолжение работы описано в [failover.md](failover.md). Для окончания демонстрации можно выполнить `dc stop`: данные сохранятся.

## 6. Что вставить в презентацию

Номера ниже относятся к текущей заготовке из 27 слайдов. После добавления страниц обновите номера в своей таблице соответствия. Справочные слайды в заготовке могут быть скрыты: в PowerPoint их можно открыть в режиме редактирования и снять отметку «Скрыть слайд».

| Требование | Что должно быть видно | Слайды заготовки |
|---|---|---|
| 2.1 | Команда hello, HTTP 200 и сообщение | 3 |
| 2.2 | Разные контейнеры frontend, API, publisher, worker | 2, 4 |
| 2.3 | Файл Compose и успешная проверка конфигурации | 4, 23 |
| 2.4 | Работающие PostgreSQL, Redis, RabbitMQ | 4 |
| 3.1 | Создание, чтение, изменение, удаление одной записи с SQL-проверкой | 5 |
| 3.2 | SQL-файл и реально созданные таблицы | 6 |
| 3.3 | MISS, HIT, Redis GET и положительный TTL | 7 |
| 3.4 | Сообщение при остановленном Worker и обработка того же event_id после запуска | 8 |
| 4.1 | Имена всех сетей, подсети, internal | 9, 24 |
| 4.2 | Действующие цепочки и разрешающие/запрещающие правила | 10, 16–22 |
| 4.3 | Весь действующий набор правил, при необходимости на нескольких страницах | 16–22 |
| 4.4 | Успешный разрешённый запрос и ошибка запрещённого соединения | 10 |
| 4.5 | Ошибка после break и успешный ответ после repair | 10 |
| 5.1 | Репликация, SIGKILL, остановленный Primary, promotion и новая запись | 11, 25–26 |
| 5.2 | Реальный лидер до сбоя, его SIGKILL, новый лидер и новое обработанное событие | 12, 27 |
| 5.3 | Созданная копия, результат реального restore, сравнение данных и обоснованные цели обслуживания | 13–14 |

Под каждым снимком напишите, что вы сделали, какой фактический результат получили и когда. Например: «После остановки Worker очередь содержит N сообщений. После запуска обработан event_id …». Подставляйте свои значения. Не подписывайте healthy как доказательство CRUD, а показанный код — как доказательство выполнения.

Слайд 15 с итогами заполняйте после прохождения сценариев. Пункты, которые не удалось воспроизвести, отметьте как непроверенные и сохраните ошибку для разбора. Утверждение «все требования выполнены» до этого использовать нельзя.
