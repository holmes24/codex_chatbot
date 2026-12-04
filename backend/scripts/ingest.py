"""Ingest approved documents from knowledge_base/documents into Qdrant.  Usage: python -m scripts.ingest"""
import json
from app.rag.pipeline import get_kb

if __name__ == "__main__":
    kb = get_kb()
    print(json.dumps(kb.ingest_directory(), indent=2))
    print("total chunks:", kb.count())
    kb.client.close()
