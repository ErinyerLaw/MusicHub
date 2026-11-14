# Запуск после PostgreSQL failover

Если Standby уже повышен до Primary и в .env указан DB_HOST=standby, старый postgres должен оставаться выключенным. Обычный bootstrap теперь останавливается с объяснением, чтобы не создать два Primary.

Для продолжения работы с повышенным узлом:

```powershell
docker compose -f compose.yaml -f compose.ha.yaml up -d --no-deps --wait standby redis rabbit1 rabbit2 rabbit3 frontend catalog playlist publisher worker gateway
```

Если .env изменился, пересоздайте только приложения:

```powershell
docker compose -f compose.yaml -f compose.ha.yaml up -d --no-deps --force-recreate --wait catalog playlist publisher worker
```

В результате DB_HOST новых процессов должен быть standby. Проверьте health и успешную запись, а также pg_is_in_recovery()=false на текущем Primary. Не запускайте сервис postgres.

Возвращение старого узла требует pg_rewind или новой базовой копии с актуального Primary. Автоматический failback в проект не входит. Переключение DB_HOST обратно без синхронизации не восстанавливает репликацию.
