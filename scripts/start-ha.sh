#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
configured_host=$(sed -n 's/^DB_HOST=//p' .env)
if [ "${DB_HOST:-$configured_host}" != postgres ]; then
  echo 'A promoted standby is configured. Keep old primary stopped; see docs/failover.md.' >&2
  exit 1
fi
# Use on a fresh HA lab. Existing base queues need explicit membership growth.
docker compose -f compose.yaml -f compose.ha.yaml up -d --wait postgres standby redis rabbit1
docker compose -f compose.yaml -f compose.ha.yaml exec -T rabbit1 rabbitmqctl await_startup
docker compose -f compose.yaml -f compose.ha.yaml up -d --wait rabbit2 rabbit3
docker compose -f compose.yaml -f compose.ha.yaml exec -T rabbit1 rabbitmqctl await_online_nodes 3
docker compose -f compose.yaml -f compose.ha.yaml up -d --build --wait
docker compose -f compose.yaml -f compose.ha.yaml exec -T rabbit1 rabbitmq-queues grow rabbit@rabbit2 all
docker compose -f compose.yaml -f compose.ha.yaml exec -T rabbit1 rabbitmq-queues grow rabbit@rabbit3 all
docker compose -f compose.yaml -f compose.ha.yaml exec -T rabbit1 rabbitmq-queues --formatter json quorum_status --vhost / musichub.events
