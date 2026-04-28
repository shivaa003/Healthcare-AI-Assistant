# 🏥 Healthcare Knowledge Chatbot

An intelligent **RAG (Retrieval-Augmented Generation)** chatbot that answers healthcare-related questions by searching medical PDFs and generating accurate responses using **Google Gemini AI**.

---

## 🌟 Features

- 📄 **PDF Document Processing** – Upload and analyze medical PDFs  
- 🔍 **Semantic Search** – Embedding-based intelligent retrieval  
- 🤖 **AI-Powered Answers** – Uses Gemini 2.0 Flash  
- 📚 **Source Attribution** – Shows document references with scores  
- 💬 **Conversation History** – Maintains context across queries  
- ⚡ **Rate Limiting Handling** – Graceful API usage control  
- 🔗 **REST API** – Easy frontend integration  
- 🎨 **React Frontend (Coming Soon)**  

---

## 🚀 Quick Start

### 🔧 Prerequisites

- Python 3.9+
- Node.js 16+ (optional frontend)
- Gemini API Key
- Pinecone API Key

---

### 📥 Installation

#### 1. Clone Repository
```bash
git clone https://github.com/yourusername/healthcare-chatbot.git
cd healthcare-chatbot
```

#### 2. Create Virtual Environment
```bash
python -m venv venv
source venv/bin/activate      # Linux/Mac
venv\Scripts\activate         # Windows
```

#### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

---

### ⚙️ Environment Setup

Create `.env` file inside **backend/**:

```env
GEMINI_API_KEY=your_gemini_api_key_here
PINECONE_API_KEY=your_pinecone_api_key_here
PINECONE_INDEX_NAME=healthcare-index

EMBEDDING_MODEL=models/gemini-embedding-001
LLM_MODEL=models/gemini-2.0-flash

CHUNK_SIZE=800
BATCH_SIZE=5
DELAY_BETWEEN_BATCHES=5
TOP_K_RESULTS=4
```

---

### 📂 Add Data
```bash
mkdir backend/data
# Add your PDF files here
```

---

### 📊 Ingest Documents
```bash
cd backend
python ingest.py
```

---

### ▶️ Run Server
```bash
uvicorn app:app --reload --host 0.0.0.0 --port 8000
```

---

### 🧪 Test API
```bash
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message":"What are the symptoms of diabetes?"}'
```

---

## 📁 Project Structure

```
healthcare-chatbot/
│
├── backend/
│   ├── app.py
│   ├── ingest.py
│   ├── query.py
│   ├── data/
│   └── requirements.txt
│
├── frontend/
│   ├── src/
│   ├── public/
│   └── package.json
│
├── .env
├── README.md
└── .gitignore
```

---

## 🛠️ Tech Stack

**Backend**
- FastAPI
- Python 3.9+

**AI Models**
- Embedding → gemini-embedding-001
- Generation → gemini-2.0-flash

**Database**
- Pinecone

---

## ⚠️ Disclaimer

This project is for educational purposes only. It does not provide medical advice. Always consult a healthcare professional.
