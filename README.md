# 🏥 Healthcare AI Assistant

A full-stack **RAG healthcare chatbot** that answers questions about diabetes,
hypertension and fever using a curated medical knowledge base — with cited
sources for every answer.

Works **out of the box with no API keys** (demo mode). Add a Gemini key and the
same UI switches to LLM-generated answers.

![stack](https://img.shields.io/badge/stack-FastAPI%20%2B%20React%20%2B%20Vite-0d9488)
![mode](https://img.shields.io/badge/runs%20offline-demo%20mode-14b8a6)

---

## ✨ Features

- **Chat assistant** with conversation history, typing indicator, copy-to-clipboard
  and markdown answers.
- **Cited sources** — every answer shows which document it came from plus a
  relevance score you can expand.
- **Knowledge base browser** — see the topics covered and every indexed document.
- **PDF upload** — drag & drop a PDF and it is chunked and searchable immediately.
- **Dashboard** — questions asked, average relevance/latency, most-asked topics,
  system mode and uptime.
- **Health indicators** — live backend status pill, demo/live mode badge.
- **Graceful demo mode** — no keys, no external vector DB, no network calls needed.
- **Optional upgrades** — Gemini answers (`GEMINI_API_KEY`), Pinecone ingestion.
- **API docs** — OpenAPI/Swagger at `/docs`.

---

## 🏗 Architecture

```
frontend/  React 18 + Vite  ──HTTP──▶  backend/  FastAPI
   ├ Chat           /api/chat                     ├ knowledge.py  (BM25 retrieval,
   ├ Knowledge Base /api/documents /api/upload    │                PDF chunking,
   └ Dashboard      /api/stats                    │                extractive answers)
                                                  └ data/*.pdf      (knowledge source)
```

**Retrieval** — `backend/knowledge.py` implements a dependency-free BM25 search
over sentence-packed chunks. PDF page furniture (running headers, page numbers,
reference lists) is stripped and prose sentences are quality-filtered, so demo
answers read like real text.

**Answering**
| Mode | Trigger | How answers are produced |
| ---- | ------- | ------------------------ |
| Demo | default | Top sentences from the best-matching chunks, ranked by query + intent terms |
| Live | `GEMINI_API_KEY` set | Gemini generates the answer from the retrieved context (retrieval stays local) |

If Gemini fails or returns nothing, the app silently falls back to demo answers.

---

## 🚀 Quick start

### 1. Backend (port 8000)
```bash
pip install -r requirements.txt
cd backend
python app.py
```
> On Debian/Ubuntu with PEP 668: `pip install --break-system-packages -r requirements.txt`

First run indexes the bundled PDFs:
```
Indexed diabetes.pdf: 69 chunks from 35 pages
PDF fever.pdf has no extractable text (likely scanned images)
Knowledge base ready: 9 documents, 107 chunks (mode=demo)
```

### 2. Frontend (port 5173)
```bash
cd frontend
npm install
npm run dev
```
Open **http://localhost:5173** — the Vite dev server proxies `/api` to `:8000`.

### 3. Production build
```bash
cd frontend && npm run build     # → frontend/dist
```

### Docker (both services)
```bash
docker compose up --build
# web: http://localhost:8080   api: http://localhost:8000/docs
```

---

## 🔑 Configuration

Copy `backend/.env.example` → `backend/.env`.

| Variable | Required | Purpose |
| -------- | -------- | ------- |
| `GEMINI_API_KEY` | no | Enables Gemini-generated answers (live mode) |
| `LLM_MODEL` | no | Default `models/gemini-2.0-flash` |
| `EMBEDDING_MODEL` | no | Reported in `/api/health` |
| `PINECONE_API_KEY` | no | Only for `backend/ingest.py` |
| `MAX_UPLOAD_MB` | no | Upload limit, default 10 |

> ⚠️ A previously committed file (`backend/new.py`) contained a hardcoded Pinecone
> key. It has been **removed** — rotate that key in your Pinecone console.

---

## 🧪 Tests

```bash
cd backend && python test.py        # smoke tests (no keys required)
cd frontend && npm run build        # builds cleanly
```

Covers health, chat (diabetes/fever/greeting), documents, suggestions,
knowledge, stats and search.

---

## 📚 Knowledge base

| Source | Content |
| ------ | ------- |
| `data/diabetes.pdf` | WHO guidelines, 35 pages |
| `data/hypertension.pdf` | WHO hypertension guideline, 20 pages |
| `data/fever.pdf` | 21 pages, **scanned images** → covered by curated guides |
| curated guides | Fever (adults & children), red flags, diabetes, hypertension, lifestyle |

Because `fever.pdf` has no extractable text, the fever topics are served by
hand-written curated guides bundled in `knowledge.py` — the app reports the PDF
as `scanned` in `/api/documents` so the UI can show it honestly.

Add your own PDFs through the **Knowledge Base → upload** panel.

---

## 📖 Documentation

- [`docs/API.md`](docs/API.md) — endpoint reference with example payloads
- `/docs` — live Swagger UI
- [`backend/.env.example`](backend/.env.example) — configuration template

---

## ⚕️ Disclaimer

Educational information only. **Not medical advice.** Always consult a qualified
healthcare professional about your personal health.
