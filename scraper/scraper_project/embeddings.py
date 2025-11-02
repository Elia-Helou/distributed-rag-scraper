import faiss
import numpy as np
import os
from sentence_transformers import SentenceTransformer
from pymongo import MongoClient

# Define path relative to this file
FAISS_INDEX_PATH = os.path.join(os.path.dirname(__file__), "..", "faiss.index")

_index = None
_model = None
_mongo = None


def get_index():
    global _index
    if _index is None:
        if os.path.exists(FAISS_INDEX_PATH):
            _index = faiss.read_index(FAISS_INDEX_PATH)
            print(f"[Embeddings] Loaded index from {FAISS_INDEX_PATH}")
        else:
            _index = faiss.IndexFlatL2(384)
            print(f"[Embeddings] Created new index")
    return _index


def get_model():
    global _model
    if _model is None:
        _model = SentenceTransformer("all-MiniLM-L6-v2")
    return _model


def get_mongo():
    global _mongo
    if _mongo is None:
        client = MongoClient("mongodb://localhost:27017/")
        _mongo = client["crawler"]["pages"]
    return _mongo


def create_embedding(url, text):
    """
    Add embedding for a document and store the mapping
    """
    model = get_model()
    index = get_index()
    col = get_mongo()

    vec = model.encode([text])

    # Get current index position
    faiss_id = index.ntotal

    # Add to FAISS
    index.add(np.array(vec, dtype="float32"))

    # Store the mapping in MongoDB
    col.update_one(
        {"url": url},
        {"$set": {"faiss_id": faiss_id}},
        upsert=False
    )

    # Save to consistent location
    faiss.write_index(index, FAISS_INDEX_PATH)
    print(f"[Embeddings] Stored embedding for: {url} at index {faiss_id}")