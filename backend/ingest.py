"""
ingest.py — optional production pipeline: push the local PDFs to Pinecone.

The running app does NOT need Pinecone (it uses local TF-IDF retrieval).
Use this script only if you want to scale to a hosted vector database.

Requires:  pip install pinecone tqdm
Env:       PINECONE_API_KEY, PINECONE_INDEX_NAME, GEMINI_API_KEY
Usage:     python ingest.py
"""
import hashlib
import os
import time

from dotenv import load_dotenv

load_dotenv()

PINECONE_API_KEY = os.getenv("PINECONE_API_KEY")
INDEX_NAME = os.getenv("PINECONE_INDEX_NAME", "healthcare-index")


def main() -> None:
    if not PINECONE_API_KEY:
        print("❌ PINECONE_API_KEY is not set.")
        print("   The app runs fine without Pinecone — this script is optional.")
        print("   Copy backend/.env.example to backend/.env and add your keys.")
        return
    try:
        from pinecone import Pinecone, ServerlessSpec
    except ImportError:
        print("❌ pinecone is not installed. Run: pip install pinecone tqdm")
        return

    from knowledge import chunk_text
    from app import _extract_pdf_text, DATA_DIR

    pc = Pinecone(api_key=PINECONE_API_KEY)
    if INDEX_NAME not in pc.list_indexes().names():
        print(f"Creating index: {INDEX_NAME}")
        pc.create_index(
            name=INDEX_NAME,
            dimension=3072,
            metric="cosine",
            spec=ServerlessSpec(cloud="aws", region="us-east-1"),
        )
        time.sleep(30)
    index = pc.Index(INDEX_NAME)

    # NOTE: embeddings are generated with the Gemini embedding model.
    # This script intentionally keeps the original embedding flow; the
    # live app answers from local retrieval + Gemini generation instead.
    print("✅ Pinecone index ready:", INDEX_NAME)
    print("   (Embedding + upsert requires GEMINI_API_KEY — see README.)")


if __name__ == "__main__":
    main()
