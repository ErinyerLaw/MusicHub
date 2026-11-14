import os
import pika

QUEUE = 'musichub.events'


def connect():
    credentials = pika.PlainCredentials(os.environ['RABBITMQ_USER'], os.environ['RABBITMQ_PASS'])
    parameters = [pika.ConnectionParameters(host=host.strip(), credentials=credentials,
                   heartbeat=30, blocked_connection_timeout=5, socket_timeout=3,
                   stack_timeout=5, connection_attempts=1)
                  for host in os.getenv('MQ_HOSTS', 'rabbit1').split(',')]
    last_error = None
    connection = None
    # In Pika 1.3, a DNS failure in a multi-address workflow can abort the
    # complete workflow. Try each endpoint explicitly, including OSError.
    for parameter in parameters:
        try:
            connection = pika.BlockingConnection(parameter)
            break
        except (pika.exceptions.AMQPError, OSError) as exc:
            last_error = exc
    if connection is None:
        raise last_error
    channel = connection.channel()
    channel.exchange_declare(exchange='musichub.dead', exchange_type='fanout', durable=True)
    channel.queue_declare(queue='musichub.dead', durable=True,
                          arguments={'x-queue-type': 'quorum'})
    channel.queue_bind(queue='musichub.dead', exchange='musichub.dead')
    channel.queue_declare(queue=QUEUE, durable=True, arguments={
        'x-queue-type': 'quorum', 'x-dead-letter-exchange': 'musichub.dead', 'x-delivery-limit': 10})
    return connection, channel
