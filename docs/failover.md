# Запуск после PostgreSQL failover

Если Standby уже повышен до Primary и в .env указан DB_HOST=standby, старый postgres должен оставаться выключенным. Скрипты распознают это состояние и запускают сохранённую систему без старого Primary.

Для обычного запуска на Windows:

```powershell
.\scripts\start-desktop.ps1
```

`start-ha.ps1` также поддерживает продолжение после failover, если Docker Desktop уже запущен. Скрипты проверяют остановку старого `postgres`, наличие данных повышенного узла и `pg_is_in_recovery()=false`. Пустой volume, неповышенная реплика, конфликт значений DB_HOST или работающий старый Primary приводят к остановке запуска. Данные не удаляются, DB_HOST не меняется. Восстановление второго узла БД остаётся отдельной операцией.

Эквивалентная ручная команда для уже проверенного повышенного узла:

```powershell
docker compose -f compose.yaml -f compose.ha.yaml up -d --no-deps --wait standby redis rabbit1 rabbit2 rabbit3 frontend catalog playlist publisher worker gateway
```

Если .env изменился, пересоздайте только приложения:

```powershell
docker compose -f compose.yaml -f compose.ha.yaml up -d --no-deps --force-recreate --wait catalog playlist publisher worker
```

В результате DB_HOST новых процессов должен быть standby. Проверьте health и успешную запись, а также pg_is_in_recovery()=false на текущем Primary. Не запускайте сервис postgres.

Возвращение старого узла требует pg_rewind или новой базовой копии с актуального Primary. Автоматический failback в проект не входит. Переключение DB_HOST обратно без синхронизации не восстанавливает репликацию.
