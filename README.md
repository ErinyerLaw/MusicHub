# MusicHub

Каталог треков, плейлисты и асинхронная статистика добавлений. Отдельные Frontend, Catalog API, Playlist API, Publisher и Statistics Worker работают через Nginx, PostgreSQL, Redis и RabbitMQ. Запуск — Docker Compose; дополнительно реализованы сегментация сетей, firewall, PostgreSQL Primary/Standby и кластер RabbitMQ.

## Скачать и запустить

Нужны Git и установленный Docker Desktop с WSL 2 и Linux containers. Первый запуск скачивает образы. Для основного приложения Python на компьютере не требуется.

Откройте PowerShell и выполните:

```powershell
git clone https://github.com/ErinyerLaw/MusicHub.git
cd MusicHub
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/start-desktop.ps1
```

Скрипт создаст `.env` со случайными паролями, соберёт и запустит контейнеры, применит firewall внутри Docker Desktop и откроет <http://localhost:8080>. При первой установке используется базовый режим. Для трёх RabbitMQ и PostgreSQL Standby:

Если MusicHub уже запускался на этом компьютере, используйте прежний каталог с его `.env`. При переходе в новую копию репозитория сначала перенесите в неё прежний `.env` и остановите старые контейнеры. Compose использует общее имя проекта `musichub`; новые случайные пароли не подходят к уже созданным volumes БД. Не удаляйте volumes ради повторного запуска.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/start-desktop.ps1 -Mode HA
```

Быстрая проверка и остановка:

```powershell
docker compose ps
curl.exe http://localhost:8080/api/catalog/hello
docker compose logs --tail 50 catalog playlist publisher worker
docker compose stop
```

Ожидаемый ответ hello: `{"message":"Hello, MusicHub!","service":"catalog"}`. Для редактирования каталога введите `ADMIN_TOKEN` из локального `.env` в поле «Управление каталогом». Сам файл `.env` не публикуется. Данные сохраняются в Docker volumes; при остановке не используйте `down -v`, если они нужны.

Если Docker Desktop установлен, но ещё не настроен, сначала завершите его первоначальную настройку и включите WSL 2. Ошибки применения firewall и диагностика описаны ниже; запуск без правил для проверки приложения — тот же скрипт с `-WithoutFirewall`.

## Материалы проекта

- [Как получить скриншоты для каждого требования](docs/screenshots-guide.md) — пошаговый запуск, команды, ожидаемые ответы и список кадров для презентации. Результаты своего запуска нужно зафиксировать самостоятельно.
- [Заготовка презентации для предзащиты, PowerPoint](docs/materials/MusicHub_Предзащита.pptx) — 27 слайдов, включая справочные. Оформленные фрагменты журналов в ней не заменяют скриншоты вашего выполнения. Снимки и численные результаты нужно заменить собственными перед защитой.
- [Подробный разбор утилит и технологий, Word](docs/materials/MusicHub_Разбор_утилит_и_технологий.docx) — от понятного объяснения к устройству инструментов.
- [Тот же разбор в Markdown](docs/tools-guide.md), [архитектура](docs/architecture.md), [путеводитель по коду](docs/project-guide.md).
- [Соответствие 16 минимальным требованиям](docs/criteria.md), [проверки и ограничения](docs/verification.md), [цели обслуживания](docs/service-objectives.md), [аварийное переключение](docs/failover.md).

Рабочие сценарии и доказательства датированы 11–14 ноября 2026 года. Это результаты конкретных запусков, а не гарантия доступности на любом компьютере. Все контейнеры находятся на одном хосте; переключение PostgreSQL ручное. Дальше приведены команды для самостоятельной проверки.

## Проверка критериев 14.11.2026

Все 16 минимальных пунктов этапов 2–5 сопоставлены со слайдами и файлами в [docs/criteria.md](docs/criteria.md). Понятное введение и разбор конкретных утилит — [docs/tools-guide.md](docs/tools-guide.md), цели обслуживания и их основания — [docs/service-objectives.md](docs/service-objectives.md).

Добавлен простой endpoint: `http://localhost:8080/api/catalog/hello` → `{"message":"Hello, MusicHub!","service":"catalog"}`. Он отвечает без запроса к БД; `/health` отдельно проверяет SQL. В Desktop проверены hello, CRUD, Redis MISS/HIT/GET/TTL, публикация и потребление. Firewall работает в Linux namespace dockerd внутри Docker Desktop WSL 2: allow200 / deny exit1 / break502 / repair200. Сохранён весь IPv4/IPv6 dump, 170 строк. С включёнными правилами **23 теста пройдены с Windows-хоста**. Обычный `start-desktop.ps1` применяет правила автоматически; `-WithoutFirewall` предназначен для диагностики без политики.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/firewall-desktop.ps1 show
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/firewall-desktop.ps1 dump
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/firewall-desktop.ps1 break
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/firewall-desktop.ps1 repair
```

Wrapper проверен с Docker Desktop 4.99 и WSL 2. Он динамически находит PID dockerd и входит через nsenter в его Linux namespace; Windows Firewall не изменяется, цепочки посторонних контейнеров не очищаются. Для обычного Linux Docker Engine используйте `sudo sh infrastructure/firewall/rules.sh apply`. В Docker Desktop правила после перезапуска Docker нужно применить заново — это делает launcher.

Отдельная VirtualBox VM больше не нужна для текущих проверок firewall. При её повторном запуске обнаружены kernel soft lockup; VM выключена. Архивные доказанные аварийные опыты HA/restore 11.11 сохранены с исходной датой. Это не новые аварийные опыты Desktop.

## Финальная проверка 13.11.2026

В Docker Desktop повторно запущена HA-конфигурация: PostgreSQL Primary/Standby и три RabbitMQ. Пройдены **23 теста**, включая сквозной сценарий с настоящими зависимостями. Проверены интерфейс, поиск, мобильная ширина и отсутствие ошибок JavaScript. Короткий probe из контейнера через gateway: 100/100 ответов, p95 5,396 мс. Это не нагрузочное испытание и не подтверждение долгосрочного SLO. Отчёты: [docs/evidence/final-2026-11-13](docs/evidence/final-2026-11-13). Аварийные опыты HA/restore датированы 11 ноября; текущая проверка firewall в Docker Desktop — 14 ноября. Подробности в [docs/verification.md](docs/verification.md).

## Запуск вручную и Linux

Нужен Docker Engine с Compose v2. Python 3.12 требуется для тестов и вспомогательных скриптов backup/probe, но не для запуска приложения из PowerShell. Docker Desktop должен работать в режиме Linux containers. Базовый режим требует примерно 2 ГБ свободной памяти для контейнеров, HA — больше. При конфликте подсетей `172.30.60.0/24`–`172.30.65.0/24` измените IP-план в Compose и firewall согласованно.

Из каталога проекта:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/init-env.ps1
docker compose config --quiet
docker compose up -d --build --wait
docker compose ps
```

Откройте <http://localhost:8080>. Чтобы управлять каталогом, возьмите `ADMIN_TOKEN` из созданного `.env` и введите в поле «Управление каталогом». Плейлисты общие для локальной демонстрации. Пароли и токен генерируются случайно, `.env` не включайте в публикуемый архив.

На Linux сгенерируйте `.env` командой `python3 scripts/init_env.py`, затем выполните те же команды Docker. Windows-генератор не требует установленного Python.

Для обычного запуска в Docker Desktop:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/start-desktop.ps1
```

Режим Auto сохраняет уже созданную HA-конфигурацию; при новой установке выбирает базовую. Для первой установки HA явно укажите `-Mode HA`. `-Mode Base` предназначен для отдельного базового стенда. После promotion Standby обычный bootstrap останавливается: продолжайте по [docs/failover.md](docs/failover.md), оставляя старый Primary выключенным.

```powershell
docker compose logs --tail 50 catalog playlist publisher worker
docker compose stop
docker compose start
```

`docker compose down` удаляет контейнеры и сети, но сохраняет данные. Не добавляйте `-v`, если данные нужны. SQL и создание ролей выполняются только при первом запуске на пустом volume; изменение `.env` не меняет пароль уже существующей БД.

## Тесты

```powershell
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt
.venv/Scripts/python.exe -m pytest tests/test_contracts.py -v
```

Linux: вместо `.venv/Scripts/python.exe` используйте `.venv/bin/python`.

Изолированные тесты подменяют БД, Redis и AMQP-канал. Они проверяют логику и порядок действий, но не доказывают подключение к инфраструктуре. Сквозной тест запускайте отдельно на настоящем стенде:

Без установки Python на Windows изолированные тесты можно выполнить в уже собранном образе: `docker compose exec -T catalog python -m pytest -p no:cacheprovider tests/test_contracts.py -v`.

```powershell
$env:ADMIN_TOKEN = (Get-Content .env | Where-Object { $_ -like 'ADMIN_TOKEN=*' }).Substring(12)
$env:RUN_STACK = '1'
.venv/Scripts/python.exe -m pytest tests/test_stack.py -v
```

Linux:

```bash
export ADMIN_TOKEN="$(sed -n 's/^ADMIN_TOKEN=//p' .env)"
RUN_STACK=1 .venv/bin/python -m pytest tests/test_stack.py -v
```

Тест выполняет реальный CRUD, MISS/HIT, обновление кэша, создание плейлиста и ожидает статистику от worker. Оставляет пустой тестовый плейлист и историю события; запускайте на отдельной БД для проверок. При обычном запуске всех тестов этот тест пропускается, если `RUN_STACK` не установлен.

Полный прогон с включённым firewall запускайте **с Windows-хоста** после установки Python-зависимостей в `.venv`:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/test-stack.ps1
```

Скрипт сам задаёт RUN_STACK, внешний BASE_URL и токен из `.env` без вывода его значения. Можно передать `-Python` с путём к подготовленному Python и `-ReportPath` для JUnit XML. Клиент внутри Catalog не имеет разрешения обращаться обратно к Gateway: такой сквозной запуск ожидаемо блокируется политикой. Изолированные тесты внутри контейнера работают отдельно.

## Ручные минимальные сценарии

1. В интерфейсе создайте трек и найдите его дважды. В инструментах разработчика браузера откройте Network, выберите запрос `tracks` и проверьте заголовок ответа `X-Cache`: при первом чтении после записи ожидается MISS, при повторном HIT. Измените трек и убедитесь, что выдача обновилась; затем удалите. Сохраните также HTTP-ответы и SQL-запросы, а не только интерфейс.
2. Создайте плейлист. Остановите worker, добавьте трек, покажите очередь; запустите worker и дождитесь счётчика:

```bash
docker compose stop worker
# Добавить трек в интерфейсе.
docker compose exec -T rabbit1 rabbitmqctl list_queues name messages_ready messages_unacknowledged consumers
docker compose start worker
docker compose logs --tail 30 publisher worker
```

3. Временно остановите Redis. Чтение каталога должно вернуться с `X-Cache: BYPASS`. Затем включите Redis. Это деградация без отказа каталога, а не HA кэша.

```bash
docker compose stop redis
curl -i http://localhost:8080/api/catalog/tracks
docker compose start redis
```

4. Схема и фактические данные:

```bash
docker compose exec -T postgres psql -U postgres -d musichub -c '\dn'
docker compose exec -T postgres psql -U postgres -d musichub -c 'TABLE playlist.outbox'
docker compose exec -T postgres psql -U postgres -d musichub -c 'TABLE statistics.processed_events'
```

## Сегментация и firewall

В Docker Desktop на Windows используйте PowerShell-обёртку. Она входит в Linux namespace Docker Engine через WSL 2; Windows Firewall при этом не меняется:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/firewall-desktop.ps1 apply
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/firewall-desktop.ps1 show
curl.exe -i http://localhost:8080/api/catalog/health
docker compose exec -T catalog python -c "import socket; socket.create_connection(('172.30.61.30',8000),2)"
# Соединение catalog -> playlist должно завершиться ошибкой.
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/firewall-desktop.ps1 break
curl.exe -i http://localhost:8080/api/catalog/health
# После break ожидается 502.
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/firewall-desktop.ps1 repair
curl.exe -i http://localhost:8080/api/catalog/health
# После repair ожидается 200.
```

Следующие команды предназначены для обычного Linux Docker Engine (хост или VM), а не PowerShell. Скрипт использует backend iptables и собственные цепочки. Перед применением убедитесь, что подсети относятся только к MusicHub.

```bash
sudo modprobe br_netfilter
sudo sysctl -w net.bridge.bridge-nf-call-iptables=1
sudo sh infrastructure/firewall/rules.sh apply
sudo sh infrastructure/firewall/rules.sh show
# Разрешённый gateway -> catalog:
curl -i http://localhost:8080/api/catalog/health
# Запрещённый catalog -> playlist (общая сеть есть, разрешения FW нет):
docker compose exec -T catalog python -c "import socket; socket.create_connection(('172.30.61.30',8000),2)"
# Команда выше должна завершиться ошибкой соединения.
sudo sh infrastructure/firewall/rules.sh break
curl -i http://localhost:8080/api/catalog/health
# Ожидается ошибка gateway, а не 200.
sudo sh infrastructure/firewall/rules.sh repair
curl -i http://localhost:8080/api/catalog/health
sudo sh infrastructure/firewall/rules.sh show
# Удалить только лабораторные правила:
sudo sh infrastructure/firewall/rules.sh remove
```

Сохраните реальный вывод правил со счётчиками до и после запросов. Для nftables backend Docker этот скрипт не предназначен. Публикуется только loopback gateway, инфраструктура не имеет host ports.

## Backup и проверка восстановления

Для сравнения одного снимка остановите писателей. Восстановление идёт в новую БД с уникальным именем, рабочая БД не перезаписывается.

```bash
docker compose stop gateway catalog playlist publisher worker
python3 scripts/backup.py backup backups/demo.dump
python3 scripts/backup.py verify backups/demo.dump
docker compose start catalog playlist publisher worker gateway
```

Windows: используйте `python` вместо `python3`. Скрипт копирует бинарный dump через `docker compose cp`, не через перенаправление PowerShell. Проверка сравнивает количество и хэш содержимого шести таблиц. Для восстановления на совершенно новом сервере сначала создайте роли из `01-init.sh`, затем примените dump; `pg_dump` одной БД не содержит глобальные роли. После просмотра результата удалите только созданную `restore_check_...`, если она больше не нужна.

## Режим HA

Базовый Compose содержит один брокер и одну БД. Это не доказательство HA. Работайте с отдельным свежим экземпляром лаборатории или осознанно расширяйте существующий. Остановка и promotion изменяют топологию необратимо без resync, поэтому не выполняйте на ценных данных.

```bash
sh scripts/start-ha.sh
docker compose -f compose.yaml -f compose.ha.yaml exec -T postgres psql -U postgres -d musichub -c 'SELECT application_name,state,sync_state FROM pg_stat_replication'
docker compose -f compose.yaml -f compose.ha.yaml exec -T standby psql -U postgres -d musichub -c 'SELECT pg_is_in_recovery(),pg_last_wal_replay_lsn()'
```

В Windows используйте `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/start-desktop.ps1 -Mode HA`: он создаст `.env`, если файл отсутствует, вызовет `start-ha.ps1` и применит firewall.

Скрипт сначала поднимает инфраструктуру, ждёт три RabbitMQ-узла, затем приложение и проверяет членство очереди. При расширении ранее созданной одноузловой очереди `rabbitmq-queues grow` добавляет членов. Сохраните `quorum_status`: три контейнера ещё не доказывают три реплики очереди.

Отказ RabbitMQ: остановите один узел аварийно с отключением restart policy, добавьте новый трек в плейлист, дождитесь статистики через оставшиеся два узла. Верните узел, снова проверьте кворум. Если primary БД уже остановлен, используйте `--no-deps` для пересоздания приложений.

```bash
docker update --restart=no "$(docker compose ps -q rabbit1)"
docker compose kill -s SIGKILL rabbit1
docker compose -f compose.yaml -f compose.ha.yaml exec -T rabbit2 rabbitmq-queues quorum_status --vhost / musichub.events
# Проверить публикацию и обработку нового события.
docker compose -f compose.yaml -f compose.ha.yaml up -d --no-deps rabbit1
docker update --restart=unless-stopped "$(docker compose ps -q rabbit1)"
```

PostgreSQL: запишите контрольную запись, убедитесь, что она пришла на standby. Зафиксируйте время, отключите restart primary и завершите его SIGKILL. Убедитесь через `docker compose ps -a`, что primary не работает. Только после этого выполните promotion:

```bash
docker update --restart=no "$(docker compose ps -q postgres)"
docker compose kill -s SIGKILL postgres
docker compose -f compose.yaml -f compose.ha.yaml exec -T standby pg_ctl -D /var/lib/postgresql/data promote
# Изменить DB_HOST=standby в .env, сохранив остальные значения.
docker compose -f compose.yaml -f compose.ha.yaml up -d --no-deps --force-recreate catalog playlist publisher worker
curl -i http://localhost:8080/api/catalog/health
# Выполнить новую запись через интерфейс и зафиксировать время восстановления.
```

Старый primary остаётся остановленным: его запуск после promotion может создать split-brain. Возврат выполняется через pg_rewind или новую basebackup. Простое изменение DB_HOST обратно не является failback. Асинхронная репликация допускает потерю данных, один успешный опыт не гарантирует RPO=0. Режим single-host HA защищает от отказа процесса/контейнера, но не ноутбука. Gateway и Redis остаются одиночными компонентами.

## Метрики и доказательства

```bash
curl http://localhost:8080/api/catalog/metrics
python3 scripts/probe.py --count 100 --interval .2
```

Показатели и обоснование целей находятся в architecture.md. `probe.py` сохраняет CSV: успешность, p95 успешных запросов, временные отметки. Нельзя выдавать короткий тест за 30-дневную доступность или оценку MTBF. RTO измеряйте от сбоя до успешной записи, RPO — по потерянным контрольным записям. Учитывайте отдельно RPO репликации и периодичность backup.

Фактический статус см. [docs/verification.md](docs/verification.md), подготовку к устному ответу — [docs/defense.md](docs/defense.md). Скриншоты и логи реальных запусков сохраняйте в `docs/evidence`. Планируемые сценарии не заменяют результаты проверок.

## Сдача

К 15.11.2026 17:00: презентация со скриншотами каждого минимального сценария, ссылка на открытый код либо архив. Ссылка на рабочий сайт нужна только если он опубликован в Интернете. Этот локальный проект самостоятельно ничего не отправляет преподавателю и не публикует секреты.
