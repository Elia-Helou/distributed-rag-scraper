# api/server.py
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
import sys
import os
import pika
import json

# Add scraper to path
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "scraper"))

from scraper_project.rag.rag import rag_query
from pymongo import MongoClient

# Initialize FastAPI
app = FastAPI(
    title="Distributed Web Scraper API",
    description="RAG-based web scraper with semantic search",
    version="1.0.0"
)

# Add CORS (so React can call this API)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Rate limiting (100 requests per hour per IP)
limiter = Limiter(key_func=get_remote_address)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# MongoDB connection
mongo = MongoClient("mongodb://localhost:27017/")
db = mongo["crawler"]
col = db["pages"]


# Request models
class SearchRequest(BaseModel):
    question: str


# Health check
@app.get("/")
def root():
    return {
        "message": "Distributed Web Scraper API",
        "status": "running",
        "endpoints": ["/raw", "/content", "/search"]
    }


# Endpoint 1: Fetch raw scraped data
@app.get("/raw")
@limiter.limit("100/hour")
def get_raw_data(request: Request, url: str):
    """
    Get raw HTML for a specific URL

    Example: GET /raw?url=https://example.com
    """
    doc = col.find_one({"url": url})

    if not doc:
        raise HTTPException(status_code=404, detail=f"URL not found: {url}")

    return {
        "url": doc["url"],
        "domain": doc["domain"],
        "raw_html": doc["raw_html"],
        "scraped_at": str(doc["_id"].generation_time)
    }


# Endpoint 2: Fetch processed/cleaned content
@app.get("/content")
@limiter.limit("100/hour")
def get_content(request: Request, url: str):
    """
    Get cleaned content for a specific URL

    Example: GET /content?url=https://example.com
    """
    doc = col.find_one({"url": url})

    if not doc:
        raise HTTPException(status_code=404, detail=f"URL not found: {url}")

    return {
        "url": doc["url"],
        "domain": doc["domain"],
        "content": doc["content"],
        "links": doc.get("links", []),
        "scraped_at": str(doc["_id"].generation_time)
    }


# Endpoint 3: Search indexed data (RAG)
@app.post("/search")
@limiter.limit("50/hour")
def search(request: Request, search_request: SearchRequest):
    """
    Semantic search using RAG

    Example: POST /search
    {
        "question": "What is Python?"
    }
    """
    question = search_request.question.strip()

    if not question:
        raise HTTPException(status_code=400, detail="Question cannot be empty")

    result = rag_query(question)

    return result

class ScrapeRequest(BaseModel):
    url: str

@app.post("/scrape")
@limiter.limit("10/hour")  # Lower limit since scraping is expensive
def trigger_scrape(request: Request, scrape_request: ScrapeRequest):
    """
    Trigger scraping of a new URL

    Example: POST /scrape
    {
        "url": "https://wikipedia.org"
    }
    """
    url = scrape_request.url.strip()

    # Basic URL validation
    if not url.startswith("http://") and not url.startswith("https://"):
        raise HTTPException(status_code=400, detail="Invalid URL format. Must start with http:// or https://")

    # Check if already scraped
    existing = col.find_one({"url": url})
    if existing:
        return {
            "status": "already_exists",
            "message": f"URL already scraped: {url}",
            "url": url
        }

    # Publish to RabbitMQ queue
    try:
        RABBITMQ_URL = os.environ.get("RABBITMQ_URL", "amqp://guest:guest@localhost:5672/%2F")
        QUEUE_NAME = os.environ.get("URL_QUEUE_NAME", "url_queue")

        params = pika.URLParameters(RABBITMQ_URL)
        connection = pika.BlockingConnection(params)
        channel = connection.channel()
        channel.queue_declare(queue=QUEUE_NAME, durable=True)

        message = json.dumps({"url": url})
        channel.basic_publish(
            exchange="",
            routing_key=QUEUE_NAME,
            body=message,
            properties=pika.BasicProperties(delivery_mode=2)
        )

        connection.close()

        return {
            "status": "queued",
            "message": f"URL added to scraping queue: {url}",
            "url": url,
            "note": "Scraping will complete in a few seconds. Use /content or /search to query the data."
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to queue URL: {str(e)}")


# Get all scraped URLs
@app.get("/urls")
@limiter.limit("100/hour")
def get_all_urls(request: Request):
    """
    Get list of all scraped URLs
    """
    urls = col.find({}, {"url": 1, "domain": 1, "_id": 0})
    return {"urls": list(urls)}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)