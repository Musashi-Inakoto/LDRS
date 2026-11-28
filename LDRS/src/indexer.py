import os
from pathlib import Path
from sentence_transformers import SentenceTransformer
import chromadb
from preprocess import load_and_chunk_documents

VECTOR_DB_DIR = Path(__file__).resolve().parent.parent / "vector_db"

def build_indices():
    docs = load_and_chunk_documents()
    if not docs:
        print("No documents found to index.")
        return

    texts = [d.get("search_text") or d["text"] for d in docs]
    ids = [d["id"] for d in docs]
    metadatas = [
        {
            "source": d["source"],
            "raw_text": d["text"],
            "section": d.get("section", ""),
            "domain": d.get("domain", ""),
            "title": d.get("title", ""),
            "act_name": d.get("act_name", ""),
        }
        for d in docs
    ]

    # 1. Setup Semantic Vector Database (ChromaDB)
    client = chromadb.PersistentClient(path=str(VECTOR_DB_DIR))
    collection_name = "legal_docs"
    
    # Reset collection if it already exists
    try:
        client.delete_collection(name=collection_name)
    except Exception:
        pass

    collection = client.create_collection(name=collection_name)

    print("Loading embedding model (Sentence Transformers)...")
    model = SentenceTransformer("all-MiniLM-L6-v2")
    
    print("Generating embeddings and adding to Vector DB...")
    embeddings = model.encode(texts, show_progress_bar=True).tolist()

    collection.add(documents=texts, embeddings=embeddings, metadatas=metadatas, ids=ids)
    print("Vector indexing complete!")

if __name__ == "__main__":
    build_indices()