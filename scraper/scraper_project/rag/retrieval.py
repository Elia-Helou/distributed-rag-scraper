# scraper/scraper_project/rag/retrieval.py
import sys
import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)

import faiss
import numpy as np
from sentence_transformers import SentenceTransformer
from pymongo import MongoClient

# Same path as embeddings.py uses
FAISS_INDEX_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "faiss.index")


def retrieve_similar_docs(query: str, top_k: int = 5):
    """
    Retrieve most similar documents from FAISS vector database
    """
    print(f"[Retrieval] Searching for: '{query}'")
    print(f"[Retrieval] Looking for index at: {FAISS_INDEX_PATH}")

    # Load model
    model = SentenceTransformer("all-MiniLM-L6-v2")

    # Check if index exists
    if not os.path.exists(FAISS_INDEX_PATH):
        print(f"[Retrieval] ❌ No FAISS index found at {FAISS_INDEX_PATH}")
        return []

    index = faiss.read_index(FAISS_INDEX_PATH)
    print(f"[Retrieval] ✅ FAISS index loaded with {index.ntotal} vectors")

    # Encode query
    query_vec = model.encode([query])

    # Search
    distances, indices = index.search(np.array(query_vec, dtype="float32"), top_k)

    # Get documents from MongoDB
    mongo = MongoClient("mongodb://localhost:27017/")
    col = mongo["crawler"]["pages"]

    results = []
    for idx, distance in zip(indices[0], distances[0]):
        doc = col.find_one({"faiss_id": int(idx)})
        if doc:
            results.append({
                "url": doc["url"],
                "content": doc.get("content", "")[:500],
                "distance": float(distance),
                "domain": doc.get("domain", "")
            })
            print(f"  ✅ Found: {doc['url']} (distance: {distance:.4f})")

    return results