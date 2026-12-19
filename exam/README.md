# MusicHub — итоговое развертывание

Эта конфигурация дополняет MusicHub по этапам 1–10. Compose-проект `musichub-exam`,
сети `172.28.60.0/24`–`172.28.66.0/24` и тома с префиксом `musichub-exam_` отделены
от первоначального экземпляра. Старый `.env` и его данные не изменяются.

## Компоненты и запросы

Внешний запрос проходит `HTTPS → OpenResty WAF → Nginx Gateway`.
Gateway отдает Frontend и направляет API-запросы:

- `/api/auth/` → Auth API → схема `identity` PostgreSQL;
- `/api/catalog/` → HAProxy → `catalog-0` или `catalog-1` в Kubernetes;
- `/api/playlists/` → Playlist API → PostgreSQL;
- Catalog читает/пишет PostgreSQL и кэширует поисковые результаты в Redis на 30 секунд;
- Playlist сохраняет изменение и outbox одной транзакцией. Publisher отправляет событие
  в quorum-очередь RabbitMQ. Worker сохраняет результат и идентификатор события одной
  транзакцией, затем отправляет ACK. Повторный `event_id` не увеличивает статистику повторно.

K3s запускается в отдельном контейнере и создает настоящие Kubernetes-поды.
StatefulSet содержит два экземпляра Catalog без собственного постоянного хранилища (данные остаются
в PostgreSQL). NodePort 32081 и 32082 направлены на конкретные поды. Поэтому распределение
запросов выполняет именно HAProxy с алгоритмом roundrobin, а не случайный второй балансировщик.
Единственный Kubernetes-узел не обеспечивает защиту от отказа всего компьютера.

## Требования и первый запуск Windows

Нужны Docker Desktop с Linux containers/WSL 2 и Python 3.12. Практический ориентир:
16 ГБ оперативной памяти на компьютере, 6–8 ГБ для Docker и не менее 10 ГБ свободного
места. Первый запуск скачивает образы, включая ELK. Не выключайте VPN и не меняйте
настройки сетевого доступа для запуска проекта.

Для Kibana выделено до 2 ГБ памяти контейнера и 1 ГБ JavaScript heap, для
Elasticsearch — до 1 ГБ контейнера. Слишком низкий heap Kibana приводил к
`JavaScript heap out of memory` при работе Discover; лимиты исправлены после проверки.
Общий лимит контейнера включает память вне heap. Настройка описана также в
[документации Elastic](https://www.elastic.co/docs/deploy-manage/production-guidance/kibana-configure-memory).

Откройте PowerShell **в корне MusicHub**, где находятся `Dockerfile`, `app` и `exam`:

Можно выполнить единый launcher:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/start-exam.ps1
```

Он использует установленный Python 3.12+ или доступный локальный Python из среды Codex,
создает `.venv`, устанавливает зависимости и запускает приложение, firewall и наблюдение.
После переключения БД автоматически выбирается безопасный `resume`. Docker Desktop
должен быть запущен. Для остановки добавьте `-Action Stop`, для состояния — `-Action Status`.
Эквивалентные отдельные команды:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r exam/requirements.txt
.\.venv\Scripts\python.exe scripts/exam.py init
.\.venv\Scripts\python.exe scripts/exam.py start
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/exam-firewall.ps1 apply
.\.venv\Scripts\python.exe scripts/exam.py monitoring
.\.venv\Scripts\python.exe scripts/exam.py logging
```

`init` генерирует случайные пароли и локальные сертификаты; существующий `exam/.env`
не перезаписывается. `start` собирает образ, запускает БД и брокеры, создает пользователей,
импортирует образ в K3s и запускает приложения. `config --quiet` выполняется до запуска.

Пароли можно посмотреть локально в редакторе в файле `exam/.env`. Не включайте его
в скриншоты, архив исходников или Git. Пользователи приложения: `admin`, `editor`, `viewer`.
Их пароли — `ADMIN_PASSWORD`, `EDITOR_PASSWORD`, `VIEWER_PASSWORD`. Поле `ADMIN_TOKEN`
относится к прежнему базовому режиму и не обходит RBAC итоговой конфигурации.

Приложение: **https://localhost:8443**.
Панель эксплуатации: **https://localhost:9443**, HTTP Basic логин `ops`, пароль из
`GRAFANA_PASSWORD`. Далее Grafana требует собственный вход `admin` с тем же паролем.
Kibana и Prometheus доступны только через защищенный локальный вход эксплуатации.
Все опубликованные порты используют TLS и привязаны к 127.0.0.1.

### Локальный центр сертификации

`exam/runtime/tls/ca.crt` — открытый сертификат локального CA. Для браузера можно
добавить его в доверенные центры сертификации **текущего пользователя**, предварительно
проверив, что это ваш созданный сертификат. Закрытый `ca.key` никому не передавайте.
Скрипты не меняют хранилище доверенных сертификатов Windows автоматически.

Проверка из Windows curl:

```powershell
curl.exe --ssl-revoke-best-effort --cacert exam/runtime/tls/ca.crt https://localhost:8443/api/catalog/hello
```

Schannel может сообщать неизвестный статус отзыва частного сертификата. Здесь
`--ssl-revoke-best-effort` допускает отсутствие публичного сервиса отзыва, сохраняя
проверку доверия и имени. Проверка реального отзыва по локальному CRL описана ниже.

## Запуск и остановка после первого развертывания

```powershell
.\.venv\Scripts\python.exe scripts/exam.py status
.\.venv\Scripts\python.exe scripts/exam.py stop
.\.venv\Scripts\python.exe scripts/exam.py resume
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/exam-firewall.ps1 apply
.\.venv\Scripts\python.exe scripts/exam.py monitoring
.\.venv\Scripts\python.exe scripts/exam.py logging
```

`stop` сохраняет контейнеры и данные. После переключения БД используйте **resume**:
он проверяет активный узел и не запускает старые Primary. Параметр `EXAM_DB_HOST` в
`exam/.env` фиксирует текущую БД. Нельзя просто заменить его на `postgres` после promotion.
Не запускайте весь Compose без учета этого состояния. Не используйте `down -v`, если
данные нужны. После перезапуска Docker применяйте firewall повторно.

## Проверки приложения и защиты

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_contracts.py tests/test_startup.py tests/test_security.py -q
.\.venv\Scripts\python.exe scripts/exam_check.py functional
.\.venv\Scripts\python.exe scripts/exam_check.py load
.\.venv\Scripts\python.exe scripts/exam_check.py waf
.\.venv\Scripts\python.exe scripts/exam_network_check.py
```

Результаты сохраняются в `exam/evidence/`, отдельно от исходного кода. Сквозные проверки
создают пользователей, плейлисты и историю событий. Тестовые треки, созданные успешно
пройденным CRUD-сценарием, удаляются. Используйте отдельный экземпляр для таких проверок.

`load` выполняет 200 запросов `/hello` с восемью параллельными клиентами через внутренний
HAProxy. В отчете — фактические ответы, p95 и количество запросов на каждый под.
Это измерение одного короткого прогона, не предельная производительность и не месячный SLO.
Нагрузочный тест идет по внутреннему пути, чтобы отдельно оценить балансировку.

Внешний вход MusicHub допускает максимум **10 запросов от IP за любые 60 секунд**,
включая статические ресурсы. Одиннадцатый возвращает 429. Для повторного WAF-теста
с теми же клиентскими адресами подождите 60 секунд. Панель эксплуатации на 9443 использует
отдельную политику TLS, ACL и вход оператора: квота приложения не мешает загрузке Grafana/Kibana.

## RBAC приложения и роли СУБД

Приложение хранит пользователей, хеши паролей, роли и разрешения в схеме `identity`.
Пароли хешируются PBKDF2-HMAC-SHA256 с индивидуальной солью и 300000 итераций.
Сессия действует час; в БД находится SHA-256-хеш случайного токена. При проверке
запрашиваются текущие права пользователя, поэтому изменение роли влияет на существующую сессию.

| Роль | Разрешения |
|---|---|
| viewer | Чтение каталога, плейлистов и статистики |
| editor | Права viewer и изменение каталога/плейлистов |
| admin | Права editor, создание пользователей и изменение их ролей |

API: `POST /api/auth/login`, `POST /api/auth/users`,
`PUT /api/auth/users/{id}/role?role=editor`, `GET /api/auth/users`.
Токен передается в `Authorization: Bearer ...`. Viewer получает 403 при записи,
анонимный клиент — 401. При недоступном Auth API доступ к данным закрывается с 503.
Сервисный ключ Playlist разрешает только чтение отдельного трека в Catalog.

Роли PostgreSQL — отдельный уровень: `catalog_app`, `playlist_app`, `worker_app`, `auth_app`
и `replicator`. Исходные GRANT находятся в `infrastructure/postgres/schema.sql`,
дополнения — в `exam/postgres/02-security.sh`. Пользователь `monitor` имеет `pg_monitor`.
Publisher пока разделяет роль `playlist_app`, поэтому его SQL-права шире доступа только к outbox.

## Сети и firewall

| Сегмент | Подсеть | Назначение |
|---|---|---|
| edge | 172.28.60.0/24 | Gateway и Frontend |
| api | 172.28.61.0/24 | Gateway, HAProxy, Playlist, Auth, Kubernetes |
| db | 172.28.62.0/24 | Подключения к PostgreSQL и репликация |
| cache | 172.28.63.0/24 | Catalog и Redis |
| mq | 172.28.64.0/24 | Publisher, Worker и RabbitMQ |
| ingress | 172.28.65.0/24 | Внешний HTTPS-вход и исходящий доступ узла K3s |
| monitoring | 172.28.66.0/24 | Метрики, журналы и инструменты эксплуатации |

Kubernetes использует также собственную сеть подов 10.42.0.0/16. При выходе к внешним
зависимостям трафик подов маскируется адресом соответствующего интерфейса узла K3s.
Отдельные правила разрешают эти соединения. NodePort не опубликованы на Windows-хосте.

`exam/build_firewall.py` формирует `exam/firewall_rules.sh` с явной матрицей соединений.
Правила применяются в Linux namespace dockerd, в цепочке `DOCKER-USER → MUSICHUB_EXAM`.
Обрабатываются только сегменты итогового экземпляра; чужие цепочки не очищаются.
Для Erlang-диагностики между узлами RabbitMQ нужны также порты 35672–35682.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/exam-firewall.ps1 show
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/exam-firewall.ps1 dump | Set-Content -Encoding utf8 exam/evidence/firewall-full.txt
```

`exam_network_check.py` подтверждает работающий Playlist через разрешенный путь,
затем запрещенное соединение Catalog → Playlist и рост счетчика REJECT.
После временного запрета Gateway → HAProxy ожидается 502; в `finally` разрешение
восстанавливается, проверяется 200. Полный вывод всех IPv4/IPv6-правил сохраняется в файл.

## TLS и WAF

OpenResty принимает TLS 1.2/1.3. ACL использует фактический адрес соединения и не доверяет
подставленному клиентом X-Forwarded-For. В `exam/.env`: `ACL_ALLOW`, `ACL_DENY`.
По умолчанию тестовый адрес 172.28.65.200 запрещен, соседний тестовый адрес разрешен.

WAF — явные правила Lua в `exam/waf/security.lua`:

1. Скользящее окно: десять допущенных запросов за 60 секунд, затем 429.
2. Сигнатуры SQL-инъекций, например `UNION SELECT` и `' OR 1=1`, ответ 403.
3. Сигнатуры XSS, например `<script>`, `javascript:` и `onerror=`, ответ 403.

Это ограниченный набор собственных правил, не эквивалент полного OWASP CRS.
Они дополняют параметризованный SQL, проверку данных и безопасную вставку текста во Frontend.

Замена сертификата и отзыв прежнего:

```powershell
.\.venv\Scripts\python.exe scripts/exam_tls.py rotate
docker compose -p musichub-exam --env-file exam/.env -f exam/compose.yaml exec -T waf /usr/local/openresty/nginx/sbin/nginx -t
docker compose -p musichub-exam --env-file exam/.env -f exam/compose.yaml exec -T waf /usr/local/openresty/nginx/sbin/nginx -s reload
```

`rotate` создает новый ключ/сертификат, добавляет прежний серийный номер в `ca.crl`.
Отдельный `revoke` только отзывает сертификат: после него нужно выпустить замену и
перезагрузить TLS-сервер. Клиентам надо передать обновленный CRL; частный CA не обеспечивает
автоматический публичный отзыв в браузерах. При компрометации ключа CA нужно заменить сам CA
и обновить доверие клиентов, а не ограничиваться заменой серверного сертификата.

```powershell
.\.venv\Scripts\python.exe scripts/exam_tls_check.py
```

Последняя команда выполняет полноценный сценарий ротации. Проверяет новый сертификат
на настоящем HTTPS-входе и запускает временный локальный TLS-сервер со старым сертификатом.
Клиент с CRL должен отклонить его с `certificate revoked`. Закрытые ключи остаются в
игнорируемом `exam/runtime/tls` и не монтируются в WAF, кроме серверного ключа.

## Надежность и восстановление

```powershell
.\.venv\Scripts\python.exe scripts/exam_reliability.py broker
.\.venv\Scripts\python.exe scripts/exam_reliability.py backup
.\.venv\Scripts\python.exe scripts/exam_reliability.py database
```

`broker` определяет фактического лидера `musichub.events`, проверяет три реплики,
отключает автоматический рестарт только выбранного контейнера и посылает ему SIGKILL.
Затем проверяет нового лидера, большинство из двух узлов и обработку новых событий.
В `finally` возвращает отключенный узел и его политику перезапуска.

`backup` создает pg_dump в `exam/runtime/backups`, восстанавливает его в новую
`restore_check_...` и сравнивает количество и контрольные суммы содержимого девяти таблиц.
Писатели останавливаются для неизменности исходной БД при сравнении, не из-за требования
самого pg_dump. Приложения запускаются обратно в `finally`. Дамп содержит хеши учетных
данных, поэтому не включается в публичный архив.

`database` проверяет репликацию контрольной записи, аварийно завершает текущий Primary,
повышает Standby, обновляет адрес БД и пересоздает stateless-поды с новым Secret.
Старый Primary остается выключенным с `restart=no`. Сценарий записывает фактическое время
восстановления вместе с завершающими проверками. Это ручное управляемое переключение,
а не автоматическая система election PostgreSQL.

Для повторной демонстрации после первого переключения предусмотрен чистый узел
`replacement` с отдельным томом. После второго можно создать новую реплику `replica`:

```powershell
docker compose -p musichub-exam --env-file exam/.env -f exam/compose.yaml --profile recovery up -d --wait --no-deps replacement
# После переключения на replacement вместо него создайте replica:
docker compose -p musichub-exam --env-file exam/.env -f exam/compose.yaml --profile recovery up -d --wait --no-deps replica
```

Перед запуском проверьте `EXAM_DB_HOST`: кандидат не должен совпадать с действующим
Primary, и его существующий том не должен содержать прежний независимый Primary.
Старые тома сохраняются. Обычный `resume` возвращает уже созданную реплику, если она есть.

## Цели обслуживания и границы измерений

| Параметр | Цель | Обоснование и проверка |
|---|---|---|
| SLO доступности | ≥99% учитываемых корректных API-запросов за 30 дней | Для локального запуска допускаются технические перерывы; месячный замер не выполнен |
| SLO задержки | ≥95% корректных запросов быстрее 1 с | Пользователь должен получать интерактивный ответ; короткий `/hello`-тест не доказывает эту цель для всех API |
| MTTR | ≤120 с в среднем по инцидентам | Ориентир для подготовленного оператора; один прогон не устанавливает среднее |
| MTBF | ≥24 ч активной эксплуатации | Цель — отказ реже одного суточного цикла; статистика длительной эксплуатации отсутствует |
| RTO БД | ≤120 с | Ручное переключение подготовленными командами; сравнивается с фактически измеренным сценарием |
| RPO БД | ≤60 с | Цель для асинхронной реплики; без контроля отставания и синхронной фиксации не является гарантией |

SLI — измеренный показатель, SLO — цель за период. SLI доступности: успешные / учитываемые
запросы. Преднамеренные некорректные запросы и превышение объявленной квоты учитываются
отдельно; реальные сбои корректных запросов исключать из SLI нельзя. Для заданного
SLO 99% бюджет неуспеха составляет 1% учитываемых запросов. Это не автоматически минуты простоя.

Все процессы находятся на одном физическом компьютере. Его отказ не компенсируется
контейнерной репликацией. Дамп остается на том же компьютере, пока оператор не перенесет
его на отдельное хранилище. WAF, HAProxy и Auth API пока одиночные компоненты.

## Метрики и журналы

Prometheus получает Linux-метрики node-exporter (это Linux-среда Docker, не Windows),
контейнерные метрики cAdvisor, Kubernetes API, PostgreSQL, Redis, RabbitMQ,
HAProxy, всех трех Nginx/OpenResty и Grafana. Для ELK/Filebeat есть read-only адаптер
их встроенных API статистики. Метрики приложения включают HTTP-счетчик и гистограмму,
ошибки входа, отправленные и обработанные события, задержку обработки.

После переключения exporter старого узла может оставаться доступен, но отдавать `pg_up=0`:
это ожидаемое наблюдение выключенного узла. Проверяйте отдельно HTTP-доступность exporter
и состояние наблюдаемой БД. Готовые панели: `MusicHub overview`, `MusicHub operations`.

Filebeat читает реальные Docker json-file журналы, Logstash нормализует поля, Elasticsearch
хранит записи, Kibana показывает индекс `musichub-logs-v2-*`. Контейнер `pod-logs` передает
stdout обоих подов Kubernetes в тот же поток. Размер локальных Docker-журналов ограничен.

`exam/logging/alerts.py` каждые 10 секунд выполняет два запроса к Elasticsearch за последние
две минуты: HTTP status ≥500 — **alert**, события `auth_failed` или `security_block` — **warning**. Уведомление
создается при переходе правила в активное состояние, сохраняется в отдельный том и stdout.
Просмотр: `https://localhost:9443/security/notifications`. Внешняя почта/мессенджер не настроены.
Источником уведомлений служат индексированные события; они не подставляются вручную.

Настройка Kibana и вывод фактических целей/источников логов:

```powershell
Get-Content -Raw exam/telemetry_probe.py | docker run --rm -i --network musichub-exam_66 --ip 172.28.66.90 musichub-exam-app:local python -
```

Материалы защиты, скриншоты, презентация, реальные пароли, закрытые ключи и дампы в
репозиторий не включаются. В архив исходников включаются только код и инструкции развертывания.
