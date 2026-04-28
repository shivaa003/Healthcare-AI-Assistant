import os
import requests
from dotenv import load_dotenv
from pinecone import Pinecone
import time

load_dotenv()

# API Keys and Models
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
PINECONE_API_KEY = os.getenv("PINECONE_API_KEY")
index_name = os.getenv("PINECONE_INDEX_NAME")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "models/gemini-embedding-001")
LLM_MODEL = os.getenv("LLM_MODEL", "models/gemini-2.0-flash")

# Initialize Pinecone
pc = Pinecone(api_key=PINECONE_API_KEY)
index = pc.Index(index_name)

def get_embedding(text, retry_count=3):
    """Generate embedding using REST API"""
    model_name = EMBEDDING_MODEL.replace("models/", "")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:embedContent?key={GEMINI_API_KEY}"
    
    payload = {
        "model": EMBEDDING_MODEL,
        "content": {
            "parts": [{"text": text}]
        }
    }
    
    for attempt in range(retry_count):
        try:
            response = requests.post(url, json=payload, timeout=30)
            if response.status_code == 200:
                result = response.json()
                embedding = result.get('embedding', {}).get('values', [])
                if embedding:
                    return embedding
        except:
            pass
        time.sleep(2)
    return None

def search_documents(query, top_k=4):
    """Search for relevant documents"""
    query_embedding = get_embedding(query)
    if not query_embedding:
        return []
    
    try:
        results = index.query(
            vector=query_embedding,
            top_k=top_k,
            include_metadata=True
        )
        return results.matches
    except:
        return []

def generate_answer(query, context):
    """Generate answer using Gemini LLM"""
    if not context:
        return "I couldn't find any relevant information."
    
    prompt = f"""You are a helpful healthcare assistant. Answer using ONLY the context below.

Context:
{context}

Question: {query}

Answer concisely. If not in context, say "I cannot find this information.""""

    model_name = LLM_MODEL.replace("models/", "")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={GEMINI_API_KEY}"
    
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.7, "maxOutputTokens": 500}
    }
    
    try:
        response = requests.post(url, json=payload, timeout=60)
        if response.status_code == 200:
            result = response.json()
            return result.get('candidates', [{}])[0].get('content', {}).get('parts', [{}])[0].get('text', '')
    except:
        pass
    
    return "I couldn't generate an answer."

def main():
    print("\n" + "=" * 60)
    print("🏥 Healthcare Knowledge Chatbot")
    print("=" * 60)
    print(f"\nModels:")
    print(f"  Embedding: {EMBEDDING_MODEL}")
    print(f"  LLM: {LLM_MODEL}")
    
    stats = index.describe_index_stats()
    print(f"\n📚 Knowledge Base: {stats.total_vector_count} documents")
    
    print("\nType 'exit' to quit\n")
    
    while True:
        query = input("\n❓ Your question: ").strip()
        
        if query.lower() in ['exit', 'quit', 'bye']:
            print("\n👋 Goodbye!")
            break
        
        if not query:
            continue
        
        print("🔍 Searching...", end="", flush=True)
        matches = search_documents(query, top_k=4)
        
        if not matches:
            print("\r❌ No information found.")
            continue
        
        print(f"\r✅ Found {len(matches)} sources")
        
        context = "\n\n".join([f"[{m.metadata.get('source', 'Unknown')}]\n{m.metadata.get('text', '')[:500]}" for m in matches[:3]])
        
        print("💭 Generating answer...", end="", flush=True)
        answer = generate_answer(query, context)
        
        print("\r" + " " * 50 + "\r", end="")
        print("\n" + "-" * 50)
        print(answer)
        print("-" * 50)
        print("\n📚 Sources:")
        for match in matches[:3]:
            print(f"  • {match.metadata.get('source', 'Unknown')} (Score: {match.score:.3f})")

if __name__ == "__main__":
    main()