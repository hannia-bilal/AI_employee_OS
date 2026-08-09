# Document & Meeting Intelligence Module

This is the **Document & Meeting Intelligence** service for **AI Employee OS**.

Owner: Absar Akbar — Team: AI Employee OS
Responsibilities covered by this module:
- OCR (scanned images & PDFs → text)
- Document search (semantic/vector search over ingested documents)
- Company knowledge base (per-company document collections, tagging, metadata)
- Document Q&A (ask natural-language questions, get grounded answers with sources)
- Meeting transcription (audio → transcript)
- Meeting intelligence (AI summary, action items, deadline extraction from transcripts)

It is built as a **standalone FastAPI microservice** so the Executive Assistant / integration
layer (Muhammad Awais's module) can call it over HTTP, the same way it will call every other
teammate's module.

---

## Architecture

```
Client / Executive Assistant (orchestrator)
        │  HTTP (REST, JSON)
        ▼
┌─────────────────────────────────────────────┐
│      Document & Meeting Intelligence         │
│                (FastAPI)                     │
│                                               │
│  routers/                                    │
│    documents.py   → upload, OCR, search, del │
│    knowledge_base.py → collections, stats    │
│    qa.py          → ask questions            │
│    meetings.py    → upload audio, summarize  │
│                                               │
│  services/                                   │
│    ocr_service.py         (Tesseract OCR)    │
│    document_processor.py  (chunk + ingest)   │
│    vector_store.py        (ChromaDB)         │
│    qa_service.py          (Claude API)       │
│    transcription_service.py (Whisper)        │
└─────────────────────────────────────────────┘
        │                          │
        ▼                          ▼
   Local vector DB           Anthropic / OpenAI APIs
   (ChromaDB, on disk)       (answers, summaries, transcription)
```

### How a document becomes searchable
1. File uploaded via `POST /documents/upload`.
2. `ocr_service` extracts raw text:
   - PDFs: tries native text extraction first (fast, exact), falls back to OCR (Tesseract) for
     scanned/image-only PDFs.
   - Images (`.png`, `.jpg`, `.jpeg`, `.tiff`): OCR via Tesseract.
3. `document_processor` splits the text into overlapping chunks.
4. `vector_store` embeds each chunk (local `sentence-transformers` model — no API cost) and stores
   it in ChromaDB, tagged with `company_id`, `doc_id`, `filename`, `chunk_index`.
5. Document is now searchable and answerable.

### How a question gets answered
1. `POST /qa/ask` with a question (+ optional `company_id` to scope the knowledge base).
2. `vector_store` retrieves the top-K most relevant chunks (semantic similarity).
3. `qa_service` sends the question + retrieved chunks to **Claude** with instructions to answer
   only from the provided context and cite which document each fact came from.
4. Response includes the answer **and** the source chunks/documents used, so the answer is
   traceable and not a hallucination.

### How a meeting gets processed
1. `POST /meetings/upload` with an audio file (`.mp3`, `.wav`, `.m4a`, etc.).
2. `transcription_service` transcribes it (OpenAI Whisper API if `OPENAI_API_KEY` is set,
   otherwise falls back to the local open-source `faster-whisper` model — no API key needed).
3. The transcript is sent to Claude to produce: a summary, action items (with owners if
   mentioned), and any deadlines/dates mentioned.
4. Everything is also stored in the knowledge base so it can later be asked about via `/qa/ask`.

---

## Setup

### 1. System dependencies (needed for OCR + PDF handling)
```bash
# Ubuntu/Debian
sudo apt-get update && sudo apt-get install -y tesseract-ocr poppler-utils ffmpeg

# macOS
brew install tesseract poppler ffmpeg
```

### 2. Python environment
```bash
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Environment variables
```bash
cp .env.example .env
# then edit .env and add your keys
```

| Variable | Required | Description |
|---|---|---|
| `ANTHROPIC_API_KEY` | Yes | Used for Q&A answers and meeting summaries |
| `OPENAI_API_KEY` | No | If set, Whisper transcription uses OpenAI's API (faster/more accurate). If not set, falls back to local open-source Whisper model |
| `CHROMA_DB_PATH` | No | Where the vector DB is stored on disk (default `./data/chroma`) |
| `UPLOAD_DIR` | No | Where uploaded files are stored (default `./data/uploads`) |
| `MAX_FILE_SIZE_MB` | No | Upload size limit (default `25`) |
| `WHISPER_LOCAL_MODEL` | No | Local whisper model size if no OpenAI key: `tiny`/`base`/`small`/`medium` (default `base`) |

### 4. Run it
```bash
uvicorn app.main:app --reload --port 8001
```
API docs (Swagger) will be live at `http://localhost:8001/docs`.

### Or run with Docker
```bash
docker compose up --build
```

---

## API Endpoints

### Documents
| Method | Endpoint | Description |
|---|---|---|
| POST | `/documents/upload` | Upload a file (PDF/image), OCR + ingest into knowledge base |
| GET | `/documents` | List all ingested documents (optionally filter by `company_id`) |
| GET | `/documents/{doc_id}` | Get metadata + extracted text for one document |
| DELETE | `/documents/{doc_id}` | Remove a document and its vectors |
| POST | `/documents/search` | Semantic search across documents (returns matching chunks) |

### Knowledge Base
| Method | Endpoint | Description |
|---|---|---|
| GET | `/knowledge-base/stats` | Document/chunk counts, per-company breakdown |
| GET | `/knowledge-base/companies` | List distinct `company_id`s in the knowledge base |

### Q&A
| Method | Endpoint | Description |
|---|---|---|
| POST | `/qa/ask` | Ask a natural-language question, get an answer with sources |

### Meetings
| Method | Endpoint | Description |
|---|---|---|
| POST | `/meetings/upload` | Upload meeting audio → transcript + summary + action items |
| GET | `/meetings` | List processed meetings |
| GET | `/meetings/{meeting_id}` | Get full transcript + summary for one meeting |

Full request/response schemas are in `app/models/schemas.py` and auto-documented at `/docs`.

---

## Example usage

```bash
# 1. Upload a document (e.g. a contract PDF)
curl -X POST http://localhost:8001/documents/upload \
  -F "file=@contract.pdf" \
  -F "company_id=acme-corp"

# 2. Ask a question about it
curl -X POST http://localhost:8001/qa/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "What is the payment term in the Acme contract?", "company_id": "acme-corp"}'

# 3. Upload a meeting recording
curl -X POST http://localhost:8001/meetings/upload \
  -F "file=@standup.mp3" \
  -F "company_id=acme-corp" \
  -F "title=Monday Standup"
```

---

## Integration notes (for Muhammad Awais / Executive Assistant module)

- This service is stateless-ish and can be called over HTTP from the orchestrator like any tool.
- Recommended: register each endpoint above as a "tool" the Executive Assistant's agent can call
  (tool-calling / function-calling pattern), e.g.:
  - `search_documents(query, company_id)` → `POST /documents/search`
  - `ask_document_question(question, company_id)` → `POST /qa/ask`
  - `get_meeting_summary(meeting_id)` → `GET /meetings/{meeting_id}`
- All endpoints accept/return JSON (except file uploads, which are `multipart/form-data`) so it
  plugs directly into a tool-calling schema.
- `company_id` is used everywhere as the tenant/scoping key — align this with whatever
  company/workspace identifier the rest of the platform uses (e.g. CRM's `company_id`).

---

## Project structure
```
document-meeting-intelligence/
├── README.md
├── requirements.txt
├── .env.example
├── .gitignore
├── Dockerfile
├── docker-compose.yml
├── app/
│   ├── main.py
│   ├── config.py
│   ├── models/
│   │   └── schemas.py
│   ├── routers/
│   │   ├── documents.py
│   │   ├── knowledge_base.py
│   │   ├── qa.py
│   │   └── meetings.py
│   ├── services/
│   │   ├── ocr_service.py
│   │   ├── document_processor.py
│   │   ├── vector_store.py
│   │   ├── qa_service.py
│   │   └── transcription_service.py
│   └── utils/
│       └── file_utils.py
├── tests/
│   ├── test_ocr.py
│   ├── test_document_processor.py
│   └── test_api.py
└── data/
    ├── uploads/
    └── chroma/
```

## Roadmap / next steps
- [ ] Speaker diarization for meeting transcripts (currently single-stream transcript)
- [ ] Support for `.docx` / `.xlsx` native ingestion (currently PDF + images)
- [ ] Auth/API-key middleware once the platform's shared auth layer is ready
- [ ] Swap local ChromaDB for a hosted vector DB when moving to production scale
