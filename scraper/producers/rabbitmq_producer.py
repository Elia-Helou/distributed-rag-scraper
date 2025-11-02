import pika
import json
import os

RABBITMQ_URL = os.environ.get("RABBITMQ_URL", "amqp://guest:guest@localhost:5672/%2F")
QUEUE_NAME = os.environ.get("URL_QUEUE_NAME", "url_queue")

def publish(url):
    params = pika.URLParameters(RABBITMQ_URL)
    connection = pika.BlockingConnection(params)
    channel = connection.channel()
    channel.queue_declare(queue=QUEUE_NAME, durable=True)

    message = json.dumps({"url": url})
    channel.basic_publish(
        exchange="",
        routing_key=QUEUE_NAME,
        body=message,
        properties=pika.BasicProperties(
            delivery_mode=2,
        )
    )
    print(f"[Producer] Published URL: {url}")
    connection.close()

if __name__ == "__main__":
    test_urls = [
        "https://example.com",
        "https://www.wikipedia.org",
        "https://www.python.org"
    ]
    for url in test_urls:
        publish(url)
