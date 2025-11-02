# scraper/scraper_project/rag/rag.py
import sys
import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)

from scraper_project.rag.retrieval import retrieve_similar_docs
from pymongo import MongoClient

print("[RAG] RAG System Loaded ✅\n")


def rag_query(question: str):
    """
    RAG: Retrieve relevant docs and return the most relevant content
    """
    print(f"[RAG] Question: {question}")

    # Retrieve relevant documents
    docs = retrieve_similar_docs(question, top_k=3)

    if not docs:
        # Get available domains from MongoDB dynamically
        mongo = MongoClient("mongodb://localhost:27017/")
        col = mongo["crawler"]["pages"]
        domains = col.distinct("domain")

        domain_list = ", ".join(domains) if domains else "no websites yet"

        return {
            "answer": f"Sorry, I couldn't find any relevant information in the scraped websites. I can only answer questions about content from: {domain_list}",
            "sources": [],
            "retrieved_docs": 0
        }

    # Check if the best match is actually relevant (distance threshold)
    if docs[0]['distance'] > 2.0:
        return {
            "answer": f"I found some content, but it doesn't seem very relevant to your question. The closest match was from {docs[0]['url']} but it may not answer your question accurately. Try asking questions more related to the scraped content.",
            "sources": [docs[0]['url']],
            "retrieved_docs": len(docs)
        }

    # Build answer from retrieved content
    answer = f"Based on the scraped content from {docs[0]['url']}:\n\n{docs[0]['content']}"

    return {
        "answer": answer,
        "sources": [d["url"] for d in docs],
        "retrieved_docs": len(docs)
    }


if __name__ == "__main__":
    # Interactive mode for testing
    print("=" * 60)
    print("RAG Query Interface")
    print("=" * 60)
    print("Type your questions (or 'quit' to exit)\n")

    while True:
        question = input("Your question: ").strip()

        if question.lower() in ['quit', 'exit', 'q']:
            print("Goodbye!")
            break

        if not question:
            continue

        result = rag_query(question)

        print(f"\n{'=' * 60}")
        print(f"Answer:\n{result['answer']}")
        print(f"\nSources:")
        for src in result['sources']:
            print(f"  - {src}")
        print(f"\nRetrieved {result.get('retrieved_docs', 0)} documents")
        print(f"{'=' * 60}\n")