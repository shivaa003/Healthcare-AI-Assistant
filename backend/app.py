# app.py - FastAPI Backend for Healthcare Chatbot
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
import os
import requests
from dotenv import load_dotenv
from pinecone import Pinecone
import time
from datetime import datetime

load_dotenv()

app = FastAPI(title="Healthcare Knowledge Chatbot API")

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173", "http://127.0.0.1:3000", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# API Keys and Models from .env
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
PINECONE_API_KEY = os.getenv("PINECONE_API_KEY")
index_name = os.getenv("PINECONE_INDEX_NAME")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "models/gemini-embedding-001")
LLM_MODEL = os.getenv("LLM_MODEL", "models/gemini-2.0-flash")

# Initialize Pinecone
pc = Pinecone(api_key=PINECONE_API_KEY)
index = pc.Index(index_name)

# Request/Response models
class ChatRequest(BaseModel):
    message: str
    conversation_history: Optional[List[Dict[str, str]]] = []

class ChatResponse(BaseModel):
    answer: str
    sources: List[Dict[str, Any]]
    timestamp: str

class HealthResponse(BaseModel):
    status: str
    vector_count: int
    index_name: str
    dimension: int
    embedding_model: str
    llm_model: str

def get_embedding(text: str, retry_count: int = 3):
    """Generate embedding using Gemini embedding model"""
    # Remove 'models/' prefix for API call if present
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
            else:
                print(f"Embedding API Error (attempt {attempt + 1}): {response.status_code}")
                
                if response.status_code == 429:
                    wait_time = 60
                    print(f"Rate limit hit. Waiting {wait_time} seconds...")
                    time.sleep(wait_time)
                elif attempt < retry_count - 1:
                    time.sleep(3)
                    
        except Exception as e:
            print(f"Request error (attempt {attempt + 1}): {str(e)[:100]}")
            if attempt < retry_count - 1:
                time.sleep(3)
    
    return None

def search_documents(query: str, top_k: int = 5):
    """Search for relevant documents"""
    query_embedding = get_embedding(query)
    
    if not query_embedding:
        print("Failed to generate query embedding")
        return []
    
    try:
        results = index.query(
            vector=query_embedding,
            top_k=top_k,
            include_metadata=True
        )
        print(f"Found {len(results.matches)} matches")
        return results.matches
    except Exception as e:
        print(f"Search error: {e}")
        return []

def generate_answer(query: str, context: str, conversation_history: List[Dict[str, str]] = None):
    """Generate answer using Gemini LLM model"""
    if not context:
        return "I couldn't find any relevant information in the documents."
    
    # Build conversation context
    conversation_text = ""
    if conversation_history and len(conversation_history) > 0:
        conversation_text = "Previous conversation:\n"
        for msg in conversation_history[-3:]:
            role = "User" if msg["role"] == "user" else "Assistant"
            conversation_text += f"{role}: {msg['content']}\n"
        conversation_text += "\n"
    
    prompt = f"""You are a helpful healthcare assistant. Answer the question using ONLY the information provided in the context below.

{conversation_text}
Current Context:
{context}

Current Question: {query}

Important Guidelines:
- Be concise, accurate, and helpful
- Only use information from the context
- If the context doesn't contain the answer, say "I cannot find this information in the available documents"
- Include the source of information when possible
- Use bullet points for lists when appropriate
- Do not provide medical advice - remind users to consult healthcare professionals

Answer:"""
    
    # Remove 'models/' prefix for API call if present
    model_name = LLM_MODEL.replace("models/", "")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={GEMINI_API_KEY}"
    
    payload = {
        "contents": [{
            "parts": [{"text": prompt}]
        }],
        "generationConfig": {
            "temperature": 0.7,
            "maxOutputTokens": 800,
            "topP": 0.95
        }
    }
    
    try:
        response = requests.post(url, json=payload, timeout=60)
        
        if response.status_code == 200:
            result = response.json()
            answer = result.get('candidates', [{}])[0].get('content', {}).get('parts', [{}])[0].get('text', '')
            return answer
        else:
            print(f"Generation error: {response.status_code} - {response.text[:200]}")
            return "I couldn't generate an answer at this time. Please try again later."
            
    except Exception as e:
        print(f"Generation request error: {e}")
        return "I couldn't generate an answer at this time. Please try again later."

def format_sources(matches: List) -> List[Dict[str, Any]]:
    """Format sources for response"""
    sources = []
    seen_sources = set()
    
    for match in matches:
        source = match.metadata.get('source', 'Unknown Document')
        if source not in seen_sources:
            seen_sources.add(source)
            sources.append({
                "title": source,
                "relevance_score": round(match.score, 3),
                "preview": match.metadata.get('text', '')[:200] + "...",
                "filename": match.metadata.get('filename', '')
            })
    
    return sources

@app.get("/")
async def root():
    return {
        "message": "Healthcare Knowledge Chatbot API",
        "status": "running",
        "embedding_model": EMBEDDING_MODEL,
        "llm_model": LLM_MODEL,
        "version": "3.0.0"
    }

@app.get("/health")
async def health_check():
    """Check system health"""
    try:
        stats = index.describe_index_stats()
        return HealthResponse(
            status="healthy",
            vector_count=stats.total_vector_count,
            index_name=index_name,
            dimension=stats.dimension,
            embedding_model=EMBEDDING_MODEL,
            llm_model=LLM_MODEL
        )
    except Exception as e:
        return HealthResponse(
            status="unhealthy",
            vector_count=0,
            index_name=index_name,
            dimension=0,
            embedding_model=EMBEDDING_MODEL,
            llm_model=LLM_MODEL
        )

@app.post("/chat")
async def chat(request: ChatRequest):
    """Process chat message and return response"""
    if not request.message.strip():
        raise HTTPException(status_code=400, detail="Message cannot be empty")
    
    print(f"\n{'='*50}")
    print(f"📝 Question: {request.message}")
    print(f"{'='*50}")
    
    # Search for relevant documents
    matches = search_documents(request.message, top_k=5)
    
    if not matches:
        return ChatResponse(
            answer="I couldn't find any relevant information in the documents. Please try asking a different question or rephrasing your query.",
            sources=[],
            timestamp=datetime.now().isoformat()
        )
    
    print(f"📚 Found {len(matches)} relevant matches")
    
    # Prepare context from top matches
    context_parts = []
    for i, match in enumerate(matches[:3], 1):
        source = match.metadata.get('source', 'Unknown')
        text = match.metadata.get('text', '')[:800]
        score = match.score
        context_parts.append(f"[Source {i}: {source} (Relevance: {score:.3f})]\n{text}")
    
    context = "\n\n---\n\n".join(context_parts)
    
    # Generate answer
    answer = generate_answer(request.message, context, request.conversation_history)
    
    # Add disclaimer if medical advice is given
    if "cannot find" not in answer.lower() and len(answer) > 50:
        answer += "\n\n---\n⚠️ **Medical Disclaimer**: This information is for educational purposes only. Please consult a healthcare professional for medical advice."
    
    # Format sources
    sources = format_sources(matches)
    
    print(f"✅ Generated answer: {len(answer)} characters")
    print(f"📚 Sources: {len(sources)} unique sources")
    
    return ChatResponse(
        answer=answer,
        sources=sources,
        timestamp=datetime.now().isoformat()
    )

@app.get("/test-embedding")
async def test_embedding():
    """Test endpoint for embedding model"""
    try:
        test_text = "This is a test sentence."
        embedding = get_embedding(test_text)
        if embedding:
            return {
                "status": "success",
                "dimension": len(embedding),
                "model": EMBEDDING_MODEL
            }
        else:
            return {"status": "error", "message": "Embedding generation failed"}
    except Exception as e:
        return {"status": "error", "message": str(e)}

@app.get("/test-generation")
async def test_generation():
    """Test endpoint for generation model"""
    test_prompt = "What is diabetes? Answer in one sentence."
    model_name = LLM_MODEL.replace("models/", "")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={GEMINI_API_KEY}"
    
    payload = {
        "contents": [{
            "parts": [{"text": test_prompt}]
        }]
    }
    
    try:
        response = requests.post(url, json=payload, timeout=30)
        if response.status_code == 200:
            result = response.json()
            answer = result.get('candidates', [{}])[0].get('content', {}).get('parts', [{}])[0].get('text', '')
            return {"status": "success", "answer": answer, "model": LLM_MODEL}
        else:
            return {"status": "error", "code": response.status_code, "message": response.text[:200]}
    except Exception as e:
        return {"status": "error", "message": str(e)}

if __name__ == "__main__":
    import uvicorn
    print("=" * 60)
    print("🏥 Healthcare Knowledge Chatbot API Server")
    print("=" * 60)
    print(f"Pinecone Index: {index_name}")
    print(f"Embedding Model: {EMBEDDING_MODEL}")
    print(f"LLM Model: {LLM_MODEL}")
    print(f"API Docs: http://localhost:8000/docs")
    print(f"Health Check: http://localhost:8000/health")
    print("=" * 60)
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)