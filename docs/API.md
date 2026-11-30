# API Reference

Base URL (local): `http://localhost:8000`
Interactive OpenAPI docs: **`/docs`** · ReDoc: **`/redoc`**

All endpoints are also available under the `/api` prefix (`/api/chat`, …).
`/health` and `/chat` are kept as legacy aliases.

---

## `GET /` — Service info
```json
{
  "service": "Healthcare AI Assistant API",
  "status": "running",
  "mode": "demo",
  "version": "2.0.0",
  "docs": "/docs"
}
```

## `GET /api/health` — Health & mode
```json
{
  "status": "healthy",
  "mode": "demo",
  "documents": 9,
  "chunks": 107,
  "embedding_model": "local-tfidf",
  "llm_model": "extractive-demo",
  "uptime_seconds": 42,
  "timestamp": "2026-11-30T05:52:37+00:00"
}
```
`mode` is `live` when `GEMINI_API_KEY` is set, otherwise `demo`.

## `POST /api/chat` — Ask a question
Request:
```json
{
  "message": "What are the symptoms of diabetes?",
  "conversation_history": [
    { "role": "user", "content": "hi" },
    { "role": "assistant", "content": "Hello! …" }
  ]
}
```
Response:
```json
{
  "answer": "Based on **Diabetes — Symptoms, Diagnosis & Management** …",
  "sources": [
    { "title": "Diabetes — Symptoms, Diagnosis & Management",
      "filename": "curated-diabetes-guide",
      "relevance_score": 1.0,
      "preview": "Diabetes is a chronic condition …" }
  ],
  "mode": "demo",
  "latency_ms": 4,
  "timestamp": "2026-11-30T05:55:33+00:00"
}
```

## `GET /api/documents` — Indexed documents
```json
{
  "documents": [
    { "filename": "diabetes.pdf", "title": "Diabetes", "pages": 35,
      "size_kb": 570.9, "scanned": false, "chunks": 69, "chars": 51152 }
  ],
  "total": 9,
  "chunks": 107
}
```

## `POST /api/upload` — Add a PDF
`multipart/form-data` with field `file`. Max 10 MB (configurable).

```json
{ "status": "indexed", "filename": "asthma.pdf", "title": "Asthma",
  "pages": 12, "chunks": 24 }
```
Scanned PDFs return `chunks: 0` and a `warning`.

## `GET /api/suggestions` — Starter questions
```json
{ "suggestions": ["What are the symptoms of diabetes?", "…"] }
```

## `GET /api/knowledge` — Topics overview
```json
{ "topics": [{ "title": "Diabetes Mellitus", "description": "…",
               "filename": "diabetes.pdf" }],
  "documents": 9, "chunks": 107 }
```

## `GET /api/stats` — Usage dashboard
```json
{
  "total_queries": 12,
  "avg_relevance": 0.86,
  "avg_latency_ms": 5,
  "documents": 9,
  "chunks": 107,
  "mode": "demo",
  "top_topics": [{ "topic": "Diabetes", "count": 7 }]
}
```

## `GET /api/search?q=…` — Raw retrieval preview
```json
{ "query": "hypertension",
  "results": [{ "source": "Hypertension", "filename": "hypertension.pdf",
                "score": 1.0, "preview": "…" }] }
```

---

## Errors
| Status | Meaning |
| ------ | ------- |
| 400 | Empty message, no query, or non-PDF upload |
| 413 | File exceeds `MAX_UPLOAD_MB` |
| 422 | PDF could not be parsed |
| 500 | Unexpected server error |

All errors use FastAPI's `{ "detail": "…" }` shape.
