# Соответствие минимальным сценариям

Редакция 14.11.2026. Проверяются 16 пунктов этапов 2–5. Номера относятся к полной презентации от 14 ноября: 15 основных и 12 скрытых справочных слайдов. Локальный запуск и демонстрация преподавателю остаются обязательной частью предзащиты; таблица не обещает оценку.

| Пункт | Доказательство | Слайд |
|---|---|---|
| 2.1 hello-world | GET /api/catalog/hello → 200, Hello, MusicHub! | 3 |
| 2.2 отдельные front/back/actions | Frontend, Catalog, Playlist, Publisher, Worker в отдельных контейнерах | 2, 4 |
| 2.3 описание запуска | compose.yaml и compose.ha.yaml, config --quiet exit 0 | 4, 23 |
| 2.4 БД, кэш, брокер установлены | Фактический ps: postgres, redis, rabbit1–3 running | 4 |
| 3.1 INSERT DELETE SELECT UPDATE | POST201, GET200, PUT200, DELETE204, GET404; SELECT после UPDATE | 5 |
| 3.2 SQL-файл схемы | infrastructure/postgres/schema.sql и фактические таблицы | 6 |
| 3.3 чтение и запись кэша | MISS, HIT, фактические Redis GET и TTL | 7 |
| 3.4 publish/consume | Worker остановлен: ready1; после запуска ready0, consumer1; событие processed и additions1 | 8 |
| 4.1 сетевые сегменты | 6 сетей и фактический network inspect | 9, 24 |
| 4.2 контроль связи | DOCKER-USER → MUSICHUB_LAB, ACCEPT/REJECT | 10, 16–22 |
| 4.3 все правила | Полный iptables-save и ip6tables-save, 170 строк без пропусков | 16–22 |
| 4.4 allow/deny | Разрешённый HTTP200; запрещённый сокет exit1 | 10 |
| 4.5 запрет нужной связи | break → HTTP502, repair → HTTP200 | 10 |
| 5.1 СУБД HA | streaming async, SIGKILL Primary, exited, promotion Standby, новая запись201 | 11, 25–26 |
| 5.2 брокер HA | SIGKILL текущего лидера rabbit3, новый лидер rabbit1 и обработка события | 12, 27 |
| 5.3 backup/restore и параметры | 6 таблиц с одинаковыми count/полными хэшами; обоснованные цели и границы измерений | 13–14 |

Свежие Desktop-проверки, hello/CRUD/cache/queue и 23 pytest — `evidence/criteria-2026-11-14`. Firewall проверен 14.11 в Linux namespace dockerd внутри Docker Desktop WSL 2, полный dump — `desktop-firewall-full.txt`. После применения правил полный набор из 23 тестов пройден с Windows-хоста; отчёты — `tests-with-firewall-host.txt/xml`. Архивные аварийные опыты HA и restore — 11.11: `11-postgres-ha.json`, `10-rabbit-ha.json`, `08-backup-restore.json`.

Первые снимки формируют читаемое представление фактических ответов и сохранённого вывода; выбор полей подписан. Полные исходные записи остаются рядом. Отдельный снимок или healthy не заменяет сквозную проверку функции.

Границы: один хост, ручной DB failover, одиночные Gateway и Redis, отсутствие TLS/пользовательских аккаунтов, нет автоматического failback и долгосрочного измерения SLO/MTBF. Правила исполняются в Linux namespace Docker Engine, а не в Windows Firewall. Отдельная VirtualBox VM сейчас выключена после kernel soft lockup; для текущего firewall она не требуется.
