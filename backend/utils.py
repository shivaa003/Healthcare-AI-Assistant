"""
utils.py — helpers for the Healthcare AI Assistant.

The retrieval helpers now delegate to the local KnowledgeBase
(see knowledge.py), so they work without Pinecone/Gemini keys.
"""
import os
import re
from typing import Dict, List

from knowledge import KnowledgeBase, chunk_text, tokenize  # noqa: F401  (re-exported)

_KB: KnowledgeBase | None = None


def get_knowledge_base() -> KnowledgeBase:
    global _KB
    if _KB is None:
        from app import KB  # reuse the app's already-loaded index
        _KB = KB
    return _KB


def clean_text(text: str) -> str:
    """Clean and normalize text."""
    text = re.sub(r"\n\s*\n", "\n\n", text)
    text = re.sub(r" +", " ", text)
    text = re.sub(r"[^\w\s\.\,\;\:\-\(\)]", "", text)
    return text.strip()


def search_similar_chunks(query: str, top_k: int = 3) -> List[Dict]:
    """Search the knowledge base (kept for backward compatibility)."""
    return get_knowledge_base().search(query, top_k=top_k)


def check_knowledge_base() -> bool:
    """Report knowledge-base status."""
    kb = get_knowledge_base()
    print(f"\n📊 Knowledge Base: {kb.document_count} documents, {kb.chunk_count} chunks")
    if kb.chunk_count == 0:
        print("  ⚠️ No content indexed. Add PDFs to backend/data/ and restart.")
        return False
    print("  ✅ Knowledge base is ready for queries")
    return True


def test_sample_queries() -> None:
    """Run a few sample queries against the knowledge base."""
    questions = [
        "What are the symptoms of diabetes?",
        "How to treat high blood pressure?",
        "What should I do if my child has fever?",
        "What is the target blood pressure for hypertension?",
        "What causes fever in children?",
    ]
    print("\n🔬 Testing Sample Queries")
    print("=" * 60)
    for q in questions:
        print(f"\n❓ Query: {q}")
        matches = search_similar_chunks(q, top_k=3)
        if matches:
            print(f"✅ Found {len(matches)} relevant chunks")
            for i, m in enumerate(matches, 1):
                print(f"   {i}. {m['source']} — Score: {m['score']:.3f}")
        else:
            print("❌ No results found")


if __name__ == "__main__":
    if check_knowledge_base():
        test_sample_queries()
