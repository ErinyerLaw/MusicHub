import json
import logging
import time
import os
from prometheus_client import Counter, Histogram, start_http_server
from uuid import UUID
from datetime import datetime, timezone
from .common import db
from .messaging import connect, QUEUE

logging.basicConfig(level=logging.INFO)
logging.getLogger('pika').setLevel(logging.WARNING)
log = logging.getLogger('worker')
EVENTS = Counter('musichub_events_processed_total', 'Consumed events', ['result'])
EVENT_LAG = Histogram('musichub_event_lag_seconds', 'Time from outbox creation to processing')


def validate_event(data):
    if not isinstance(data, dict):
        raise ValueError('object required')
    if not isinstance(data.get('event_id'), str):
        raise ValueError('event_id must be a UUID string')
    UUID(data['event_id'])
    if data['type'] not in ('track_added', 'track_removed'):
        raise ValueError('unknown type')
    for key in ('track_id', 'playlist_id'):
        if type(data[key]) is not int or data[key] <= 0:
            raise ValueError('positive integer required')
    stamp = datetime.fromisoformat(data['occurred_at'])
    if stamp.tzinfo is None:
        raise ValueError('timezone required')
    return data


def apply_event(con, data):
    inserted = con.execute('''INSERT INTO statistics.processed_events(event_id)
        VALUES (%s) ON CONFLICT DO NOTHING RETURNING event_id''', (data['event_id'],)).fetchone()
    if not inserted:
        return False
    if data['type'] == 'track_added':
        con.execute('''INSERT INTO statistics.track_stats(track_id,additions) VALUES (%s,1)
            ON CONFLICT (track_id) DO UPDATE SET additions=statistics.track_stats.additions+1''', (data['track_id'],))
    return True


def callback(channel, method, properties, body):
    try:
        data = validate_event(json.loads(body))
    except (ValueError, KeyError, TypeError):
        log.warning('invalid message -> dead letter')
        channel.basic_nack(delivery_tag=method.delivery_tag, requeue=False)
        EVENTS.labels('invalid').inc()
        return
    try:
        with db() as con:
            applied = apply_event(con, data)
        lag = (datetime.now(timezone.utc) - datetime.fromisoformat(data['occurred_at'])).total_seconds()
        EVENTS.labels('applied' if applied else 'duplicate').inc()
        EVENT_LAG.observe(max(0,lag))
        log.info('processed event_id=%s applied=%s lag_seconds=%.3f', data['event_id'], applied, lag)
        channel.basic_ack(delivery_tag=method.delivery_tag)
    except Exception:
        log.exception('transaction failed; requeue')
        time.sleep(1)
        channel.basic_nack(delivery_tag=method.delivery_tag, requeue=True)


def main():
    if os.getenv('METRICS_PORT'):
        start_http_server(int(os.environ['METRICS_PORT']))
    while True:
        connection = None
        try:
            connection, channel = connect()
            channel.basic_qos(prefetch_count=10)
            channel.basic_consume(queue=QUEUE, on_message_callback=callback, auto_ack=False)
            channel.start_consuming()
        except Exception:
            log.exception('worker reconnect in 2s')
            time.sleep(2)
        finally:
            if connection and connection.is_open:
                connection.close()


if __name__ == '__main__':
    main()
