"""A confirmed publish can be duplicated after a DB failure; event_id stays stable."""
import json
import logging
import time
import os
from prometheus_client import Counter, start_http_server
import pika
from .common import db
from .messaging import connect, QUEUE

logging.basicConfig(level=logging.INFO)
logging.getLogger('pika').setLevel(logging.WARNING)
log = logging.getLogger('publisher')
PUBLISHED = Counter('musichub_events_published_total', 'Broker-confirmed events marked in outbox')


def publish_one(channel):
    with db() as con:
        row = con.execute('''SELECT event_id,payload,occurred_at FROM playlist.outbox
            WHERE published_at IS NULL ORDER BY occurred_at
            FOR UPDATE SKIP LOCKED LIMIT 1''').fetchone()
        if not row:
            return False
        payload = dict(row['payload'], occurred_at=row['occurred_at'].isoformat())
        channel.basic_publish(exchange='', routing_key=QUEUE, body=json.dumps(payload).encode(),
            properties=pika.BasicProperties(delivery_mode=2, content_type='application/json',
                                             message_id=str(row['event_id'])), mandatory=True)
        con.execute('UPDATE playlist.outbox SET published_at=now() WHERE event_id=%s', (row['event_id'],))
    log.info('published event_id=%s', row['event_id'])
    PUBLISHED.inc()
    return True


def main():
    if os.getenv('METRICS_PORT'):
        start_http_server(int(os.environ['METRICS_PORT']))
    while True:
        connection = None
        try:
            connection, channel = connect()
            channel.confirm_delivery()
            while True:
                if not publish_one(channel):
                    connection.sleep(.4)
                else:
                    connection.process_data_events(time_limit=0)
        except Exception:
            log.exception('publisher reconnect in 2s')
            time.sleep(2)
        finally:
            if connection and connection.is_open:
                connection.close()


if __name__ == '__main__':
    main()
