import os
import sys
import pika
import json
import subprocess
import ray

# Dynamically find the ROOT - works everywhere
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

RABBITMQ_URL = os.environ.get("RABBITMQ_URL", "amqp://guest:guest@localhost:5672/%2F")
QUEUE_NAME = os.environ.get("URL_QUEUE_NAME", "url_queue")

ray.init(ignore_reinit_error=True)

visited = set()


def launch_spider(start_url):
    """Launch Scrapy spider as subprocess."""
    project_dir = os.path.join(ROOT, "scraper_project")
    cmd = ["scrapy", "crawl", "generic_spider", "-a", f"start_url={start_url}"]
    subprocess.run(cmd, cwd=project_dir)


@ray.remote
def spider_task(start_url):
    import sys
    import os

    # Dynamically calculate ROOT in the Ray worker
    # __file__ points to ray_worker.py which is in scraper/workers/
    # Go up one level (..) to get to scraper/
    ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    if ROOT not in sys.path:
        sys.path.insert(0, ROOT)

    from scraper_project.spiders.generic_spider import crawl_url
    from scraper_project.processor import process_raw_html
    from scraper_project.embeddings import create_embedding
    from pymongo import MongoClient

    mongo = MongoClient("mongodb://localhost:27017/")
    db = mongo["crawler"]
    col = db["pages"]

    if not hasattr(spider_task, "visited"):
        spider_task.visited = set()

    if start_url in spider_task.visited:
        print(f"[Ray Worker] ⛔ Skipping duplicate: {start_url}")
        return
    spider_task.visited.add(start_url)

    print(f"[Ray Worker] Crawling: {start_url}")
    data = crawl_url(start_url)
    if not data:
        print(f"[Ray Worker] ❌ Failed: {start_url}")
        return

    cleaned = process_raw_html(data.get("raw_html", ""))
    final_data = {**data, **cleaned}

    col.update_one({"url": start_url}, {"$set": final_data}, upsert=True)
    print(f"[Ray Worker] ✅ Stored: {start_url}")

    create_embedding(start_url, cleaned.get("content", ""))


def callback(ch, method, properties, body):
    message = json.loads(body)
    url = message.get("url")
    if url:
        print(f"[Ray Worker] Received URL: {url}")
        spider_task.remote(url)
    ch.basic_ack(delivery_tag=method.delivery_tag)


def main():
    params = pika.URLParameters(RABBITMQ_URL)
    connection = pika.BlockingConnection(params)
    channel = connection.channel()
    channel.queue_declare(queue=QUEUE_NAME, durable=True)
    print(f"[*] Waiting for messages in queue '{QUEUE_NAME}'...")

    channel.basic_qos(prefetch_count=1)
    channel.basic_consume(queue=QUEUE_NAME, on_message_callback=callback)

    try:
        channel.start_consuming()
    except KeyboardInterrupt:
        print("Interrupted, closing connection...")
        channel.stop_consuming()
    connection.close()


if __name__ == "__main__":
    main()