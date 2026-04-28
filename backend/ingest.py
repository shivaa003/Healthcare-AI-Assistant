import os
import hashlib
import time
import requests
from dotenv import load_dotenv
from tqdm import tqdm
from pinecone import Pinecone, ServerlessSpec
from pypdf import PdfReader

# Load environment variables
load_dotenv()

# API Keys and Models
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
PINECONE_API_KEY = os.getenv("PINECONE_API_KEY")
index_name = os.getenv("PINECONE_INDEX_NAME")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "models/gemini-embedding-001")

# Initialize Pinecone
pc = Pinecone(api_key=PINECONE_API_KEY)

def create_pinecone_index():
    """Create Pinecone index with correct dimensions (3072 for gemini-embedding-001)"""
    try:
        if index_name not in pc.list_indexes().names():
            print(f"Creating index: {index_name}")
            pc.create_index(
                name=index_name,
                dimension=3072,
                metric="cosine",
                spec=ServerlessSpec(
                    cloud="aws",
                    region="us-east-1"
                )
            )
            print("Waiting for index to initialize...")
            time.sleep(30)
        else:
            print(f"Index '{index_name}' already exists")
            stats = pc.Index(index_name).describe_index_stats()
            print(f"  Dimension: {stats.dimension}")
            print(f"  Vector count: {stats.total_vector_count}")
        return True
    except Exception as e:
        print(f"Error creating index: {e}")
        return False

def read_pdf(filepath):
    """Read PDF file and extract text"""
    try:
        reader = PdfReader(filepath)
        text = ""
        for page_num, page in enumerate(reader.pages):
            page_text = page.extract_text()
            if page_text:
                text += f"\n\n[Page {page_num + 1}]\n{page_text}"
        return text
    except Exception as e:
        print(f"Error reading PDF {filepath}: {e}")
        return ""

def chunk_text(text, chunk_size=800):
    """Split text into chunks with overlap"""
    chunks = []
    pages = text.split("\n\n[Page ")
    
    for page_idx, page in enumerate(pages):
        if not page.strip():
            continue
            
        if not page.startswith("[Page") and page_idx > 0:
            page = "[Page " + page
            
        words = page.split()
        current_chunk = []
        current_size = 0
        
        for word in words:
            current_chunk.append(word)
            current_size += len(word) + 1
            
            if current_size >= chunk_size:
                chunk_text = " ".join(current_chunk)
                chunks.append(chunk_text)
                overlap_words_count = max(1, int(len(current_chunk) * 0.2))
                current_chunk = current_chunk[-overlap_words_count:]
                current_size = sum(len(w) + 1 for w in current_chunk)
        
        if current_chunk:
            chunk_text = " ".join(current_chunk)
            chunks.append(chunk_text)
    
    return chunks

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
            
            if response.status_code == 429:
                wait_time = 60
                print(f"Rate limit hit. Waiting {wait_time} seconds...")
                time.sleep(wait_time)
            elif attempt < retry_count - 1:
                time.sleep(5)
                
        except Exception as e:
            print(f"Error: {e}")
            if attempt < retry_count - 1:
                time.sleep(5)
    
    return None

def process_pdfs():
    """Process all PDFs in data folder"""
    data_folder = "data"
    if not os.path.exists(data_folder):
        os.makedirs(data_folder)
        print(f"Created {data_folder} folder. Please add your PDF files.")
        return [], []
    
    pdf_files = [f for f in os.listdir(data_folder) if f.endswith('.pdf')]
    
    if not pdf_files:
        print(f"No PDF files found in {data_folder} folder.")
        return [], []
    
    all_chunks = []
    chunk_metadata = []
    
    for pdf_file in pdf_files:
        filepath = os.path.join(data_folder, pdf_file)
        print(f"\nProcessing: {pdf_file}")
        
        text = read_pdf(filepath)
        if not text:
            print(f"  No text extracted from {pdf_file}")
            continue
        
        source_name = pdf_file.replace('.pdf', '').replace('_', ' ').title()
        chunk_size = int(os.getenv("CHUNK_SIZE", 800))
        chunks = chunk_text(text, chunk_size=chunk_size)
        
        print(f"  Created {len(chunks)} chunks")
        
        for i, chunk in enumerate(chunks):
            chunk_id = hashlib.md5(f"{source_name}_{i}_{chunk[:50]}".encode()).hexdigest()[:16]
            all_chunks.append(chunk)
            chunk_metadata.append({
                "id": chunk_id,
                "source": source_name,
                "filename": pdf_file,
                "chunk_index": i
            })
    
    return all_chunks, chunk_metadata

def main():
    print("=" * 60)
    print("Healthcare Knowledge Base Ingestion")
    print("=" * 60)
    
    print(f"\nEmbedding Model: {EMBEDDING_MODEL}")
    print(f"Dimension: 3072")
    
    print("\n1. Setting up Pinecone...")
    if not create_pinecone_index():
        print("Failed to setup Pinecone. Exiting.")
        return
    
    index = pc.Index(index_name)
    
    print("\n2. Processing PDF files...")
    chunks, metadata = process_pdfs()
    
    if not chunks:
        print("No content to process. Please add PDF files to the 'data' folder.")
        return
    
    print(f"\n3. Generating embeddings for {len(chunks)} chunks...")
    
    batch_size = int(os.getenv("BATCH_SIZE", 5))
    delay = int(os.getenv("DELAY_BETWEEN_BATCHES", 5))
    successful = 0
    
    for i in tqdm(range(0, len(chunks), batch_size), desc="Processing batches"):
        batch_end = min(i + batch_size, len(chunks))
        batch_chunks = chunks[i:batch_end]
        batch_metadata = metadata[i:batch_end]
        
        vectors = []
        
        for j, (chunk, meta) in enumerate(zip(batch_chunks, batch_metadata)):
            embedding = get_embedding(chunk)
            
            if embedding:
                vectors.append({
                    "id": meta["id"],
                    "values": embedding,
                    "metadata": {
                        "text": chunk[:1500],
                        "source": meta["source"],
                        "filename": meta["filename"]
                    }
                })
                successful += 1
        
        if vectors:
            try:
                index.upsert(vectors=vectors)
            except Exception as e:
                print(f"\nError uploading batch: {e}")
        
        if i + batch_size < len(chunks):
            time.sleep(delay)
    
    print(f"\n✅ Ingestion complete!")
    print(f"   Successfully processed: {successful}/{len(chunks)} chunks")
    
    if successful > 0:
        stats = index.describe_index_stats()
        print(f"\n📊 Index Statistics:")
        print(f"   Total vectors: {stats.total_vector_count}")
        print(f"   Dimension: {stats.dimension}")
    
    print("=" * 60)

if __name__ == "__main__":
    main()