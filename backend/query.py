"""
query.py — interactive CLI for the Healthcare AI Assistant.

Usage:  python query.py
Works without API keys (demo mode). Set GEMINI_API_KEY in .env for
Gemini-powered answers.
"""
import os

from dotenv import load_dotenv

load_dotenv()

from knowledge import KnowledgeBase, CURATED_GUIDES, generate_extractive_answer  # noqa: E402
from app import KB  # noqa: E402  (already loaded with documents)


def main() -> None:
    print("\n" + "=" * 60)
    print("🏥 Healthcare AI Assistant (CLI)")
    print("=" * 60)
    print(f"Knowledge base: {KB.document_count} documents, {KB.chunk_count} chunks")
    print("Type 'exit' to quit\n")

    while True:
        query = input("\n❓ Your question: ").strip()
        if query.lower() in {"exit", "quit", "bye"}:
            print("\n👋 Goodbye!")
            break
        if not query:
            continue

        matches = KB.search(query, top_k=4)
        answer = generate_extractive_answer(query, matches)

        print("\n" + "-" * 50)
        print(answer)
        print("-" * 50)
        if matches:
            print("\n📚 Sources:")
            for m in matches[:3]:
                print(f"  • {m['source']} (Score: {m['score']:.3f})")


if __name__ == "__main__":
    main()
