# MusicHub

## Итоговая конфигурация

Для этапов 1–10 используйте отдельное развертывание из [exam/README.md](exam/README.md).
В нём есть два Kubernetes-пода Catalog, HAProxy, Auth API с RBAC, TLS, IP ACL,
WAF, Prometheus/Grafana и ELK. Оно запускается как `musichub-exam` и не использует
тома первоначального проекта `musichub`. Прежние команды ниже относятся к базовой конфигурации.

Установите Docker Desktop с Linux containers/WSL 2 и Python 3.12+. Запустите Docker Desktop,
затем выполните из корня репозитория:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/start-exam.ps1
```

Для остановки с сохранением данных добавьте `-Action Stop`, для проверки состояния —
`-Action Status`. После переключения PostgreSQL launcher выбирает безопасное возобновление
с активным Primary. Полные команды, требования к ресурсам и сценарии проверок приведены
в [exam/README.md](exam/README.md).

Приложение: **https://localhost:8443**. Панель эксплуатации: **https://localhost:9443**.
Случайные пароли находятся только в локальном `exam/.env`. Презентация и материалы
защиты распространяются отдельно от репозитория.

Каталог треков, плейлисты и асинхронная статистика добавлений. Компоненты: Frontend, Nginx API Gateway, Catalog API, Playlist API, Publisher, Statistics Worker, PostgreSQL, Redis, RabbitMQ.

## Запуск базовой конфигурации на Windows

Установите Git и Docker Desktop. В Docker Desktop должны быть включены WSL 2 и Linux containers. Первый запуск скачивает образы и собирает приложение.

```powershell
git clone https://github.com/ErinyerLaw/MusicHub.git
cd MusicHub
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/start-desktop.ps1
```

Откройте <http://localhost:8080>. Скрипт создаёт `.env` со случайными паролями, запускает контейнеры и применяет сетевые правила внутри Docker Desktop. Python на компьютере для этого не требуется.

Для редактирования каталога введите `ADMIN_TOKEN` из локального `.env` в поле управления каталогом. Не публикуйте этот файл. Плейлисты общие для локального экземпляра.

Если MusicHub уже запускался на компьютере, используйте прежний каталог и его `.env`. При переходе в новую копию сначала перенесите прежний `.env` и остановите старые контейнеры. Имя Compose-проекта — `musichub`: новые пароли не меняют пароли существующей БД в volume.

## Конфигурация HA

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/start-desktop.ps1 -Mode HA
```

Базовый режим содержит одну БД и один RabbitMQ. HA добавляет асинхронный PostgreSQL Standby и ещё два RabbitMQ. Очередь `musichub.events` должна иметь три участника:

```powershell
docker compose -f compose.yaml -f compose.ha.yaml ps
docker compose -f compose.yaml -f compose.ha.yaml exec -T rabbit1 rabbitmq-queues quorum_status --vhost / musichub.events
docker compose -f compose.yaml -f compose.ha.yaml exec -T postgres psql -U postgres -d musichub -c 'SELECT application_name,state,sync_state FROM pg_stat_replication'
```

Режим Auto в launcher сохраняет уже созданную HA-конфигурацию. После promotion и установки `DB_HOST=standby` тот же launcher проверяет сохранённые данные и запускает компоненты без старого Primary. Для выключенного старого узла отключается автоматический перезапуск. При работающем старом Primary, неповышенной или пустой реплике запуск прекращается. Возвращение второго узла БД в репликацию выполняется отдельно: [docs/failover.md](docs/failover.md).

## Проверка запуска

```powershell
docker compose ps
curl.exe -i http://localhost:8080/api/catalog/hello
curl.exe -i http://localhost:8080/api/catalog/health
curl.exe -i http://localhost:8080/api/playlists/health
docker compose logs --tail 50 catalog playlist publisher worker
```

Hello возвращает сообщение `Hello, MusicHub!`. Health API проверяет SQL. При запросах каталога `X-Cache: MISS` означает загрузку из БД и запись кэша, `HIT` — чтение кэша, `BYPASS` — чтение БД без кэша.

## Сетевые правила

На хосте опубликован только `127.0.0.1:8080`. Используются сети ingress, edge, api, db, cache, mq с подсетями `172.30.60.0/24`–`172.30.65.0/24`. При конфликте с существующими сетями изменяйте адреса в Compose и правилах firewall согласованно.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/firewall-desktop.ps1 apply
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/firewall-desktop.ps1 show
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/firewall-desktop.ps1 dump
```

Wrapper работает в Linux namespace dockerd через WSL 2 и nsenter. Windows Firewall он не изменяет. После перезапуска Docker правила нужно применить снова, launcher делает это автоматически. Для диагностики приложения без этой политики:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/start-desktop.ps1 -WithoutFirewall
```

Для удаления только правил MusicHub:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/firewall-desktop.ps1 remove
```

## Linux Docker Engine

Нужны Docker Compose v2 и Python 3 для генератора `.env`:

```bash
git clone https://github.com/ErinyerLaw/MusicHub.git
cd MusicHub
python3 scripts/init_env.py
docker compose config --quiet
docker compose up -d --build --wait
sudo modprobe br_netfilter
sudo sysctl -w net.bridge.bridge-nf-call-iptables=1
sudo sh infrastructure/firewall/rules.sh apply
```

Для HA после создания `.env`: `sh scripts/start-ha.sh`. Правила рассчитаны на iptables backend Docker Engine. SQL-схема и роли создаются при первом запуске на пустом volume. Изменение `.env` не переинициализирует существующую БД.

## Тесты

Нужен Python 3.12. Изолированные тесты проверяют логику с подменой внешних зависимостей:

```powershell
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt
.venv/Scripts/python.exe -m pytest tests/test_contracts.py tests/test_startup.py -v
```

Полный набор с настоящими запущенными зависимостями выполняйте с Windows-хоста:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/test-stack.ps1
```

Скрипт читает токен из `.env` без вывода значения. Сквозной тест выполняет CRUD, проверку кэша и обработку события. Он оставляет тестовый плейлист и историю события, поэтому используйте отдельный экземпляр для проверок. При включённом firewall запросы из Catalog обратно к Gateway запрещены: полный набор следует запускать с хоста.

На Linux путь к Python окружения — `.venv/bin/python`. Для сквозного теста задайте `RUN_STACK=1` и `ADMIN_TOKEN` из своего `.env`, затем выполните `python -m pytest tests/test_stack.py -v` из этого окружения.

## Резервная копия и проверка восстановления

Остановите писателей на время создания и сравнения снимка. Для HA добавьте `-f compose.ha.yaml` к командам Compose и `--ha` к командам backup.py. Ниже действующая БД — `postgres`:

```powershell
docker compose stop gateway catalog playlist publisher worker
.venv/Scripts/python.exe scripts/backup.py backup backups/local.dump
.venv/Scripts/python.exe scripts/backup.py verify backups/local.dump
docker compose start catalog playlist publisher worker gateway
```

Существующий файл копии не перезаписывается: выбирайте новое имя для следующей копии. Проверка восстанавливает dump в отдельную `restore_check_...`, сравнивает содержимое шести таблиц и оставляет эту БД для осмотра. После promotion используйте `--service standby` и инструкции [failover.md](docs/failover.md). На новом сервере сначала должны существовать роли из `infrastructure/postgres/01-init.sh`.

## Остановка и сохранение данных

```powershell
docker compose stop
```

Для HA учитывайте оба файла Compose. Данные хранятся в Docker volumes. `docker compose down` удаляет контейнеры и сети, сохраняя volumes. Не добавляйте `-v`, если данные нужны. Все контейнеры работают на одном хосте, поэтому репликация не защищает от отказа этого компьютера. PostgreSQL переключается вручную, Redis и Gateway остаются одиночными компонентами.

## Если запуск не удался

- Проверьте, что Docker Desktop запущен в режиме Linux containers и первоначальная настройка WSL завершена.
- Убедитесь, что порт 8080 свободен и подсети проекта не конфликтуют с вашими сетями.
- При ошибке пароля проверьте, что используете `.env`, с которым создавались текущие volumes. Не удаляйте данные для исправления пароля.
- Для диагностики используйте `docker compose logs --tail 100` и `docker compose ps`.
- Если установлен `DB_HOST=standby`, следуйте `docs/failover.md`, сохраняя старый Primary выключенным.
