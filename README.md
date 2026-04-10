# FinBot — Internal AI Q&A Assistant

FinBot is an internal RAG-based chatbot for **FinSolve Technologies**. Employees ask natural language questions about company documents and get accurate, source-cited answers — filtered by their role so they only see what they are permitted to access.

---

## Project Structure

```
FinBot/
├── backend/            # FastAPI Python API
├── frontend/           # Next.js React UI
├── data/               # Source documents (one sub-folder per collection)
│   ├── general/
│   ├── finance/
│   ├── engineering/
│   ├── marketing/
│   └── hr/
```

---

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | Next.js 14, Tailwind CSS, Recharts |
| Backend | FastAPI (Python 3.11), Pydantic |
| Vector DB | Qdrant (local embedded, no Docker needed) |
| Relational DB | MySQL 8 |
| Embeddings | `all-MiniLM-L6-v2` — local, 384-dim vectors |
| LLM | Groq API (`llama-3.3-70b-versatile`) |
| Auth | JWT HS256 + bcrypt |
| Doc Parsing | Docling (PDF/DOCX), csv.DictReader (CSV) |
| Evaluation | RAGAs + langchain-groq |

---

## System Architecture

```
┌─────────────────────────────────────────────────────┐
│                  Next.js Frontend                   │
│          Login  │  Chat  │  Admin Panel             │
└───────────────────────┬─────────────────────────────┘
                        │ HTTPS  +  Authorization: Bearer <JWT>
                        │
┌───────────────────────▼─────────────────────────────┐
│                  FastAPI Backend                     │
│                                                     │
│  ┌──────────────────────────────────────────────┐   │
│  │           LAYER 1 — AUTHENTICATION           │   │
│  │  JWT decoded → username + role extracted     │   │
│  │  Invalid / expired token → 401 Unauthorized  │   │
│  └──────────────────────┬───────────────────────┘   │
│                         │ role confirmed             │
│  ┌──────────────────────▼───────────────────────┐   │
│  │           LAYER 2 — INPUT GUARDRAILS         │   │
│  │  Rate limit · PII · Abuse · Injection ·      │   │
│  │  Off-topic   (regex + LLM classifier)        │   │
│  └──────────────────────┬───────────────────────┘   │
│                         │ query is safe              │
│  ┌──────────────────────▼───────────────────────┐   │
│  │           SEMANTIC ROUTER                    │   │
│  │  Classifies query →  finance_route /         │   │
│  │  engineering_route / hr_route / general etc. │   │
│  │  route_collections = [finance, general] etc. │   │
│  └──────────────────────┬───────────────────────┘   │
│                         │ route_collections          │
│  ┌──────────────────────▼───────────────────────┐   │
│  │           LAYER 3 — RBAC INTERSECTION        │   │
│  │                                              │   │
│  │  role_access[role] = allowed_collections     │   │
│  │  e.g. "engineering" → [general, engineering] │   │
│  │                                              │   │
│  │  final = role_access ∩ route_collections     │   │
│  │                                              │   │
│  │  If route needs dept user can't access       │   │
│  │  → DENIED immediately (no retrieval / LLM)  │   │
│  └──────────────────────┬───────────────────────┘   │
│                         │ allowed collections        │
│  ┌──────────────────────▼───────────────────────┐   │
│  │           LAYER 4 — QDRANT FILTER (RBAC)     │   │
│  │  filter: { collection: { $in: allowed } }    │   │
│  │  Vectors outside allowed set NEVER returned  │   │
│  │  Top-5 chunks by cosine similarity returned  │   │
│  └──────────────────────┬───────────────────────┘   │
│                         │ relevant chunks            │
│  ┌──────────────────────▼───────────────────────┐   │
│  │           LLM SERVICE  (Groq)                │   │
│  │  System prompt includes role + collections   │   │
│  │  Answer generated only from retrieved chunks │   │
│  └──────────────────────┬───────────────────────┘   │
│                         │                           │
└─────────────────────────┼───────────────────────────┘
                          │
          ┌───────────────┴────────────────┐
          │                                │
     ┌────▼─────┐                   ┌──────▼──────┐
     │  MySQL   │                   │   Qdrant    │
     │  users   │                   │  vectors    │
     │  docs    │                   │  + chunks   │
     │  logs    │                   │  + payload  │
     └──────────┘                   └─────────────┘
```

**RBAC enforcement summary — 3 independent layers:**

| Layer | Where | What it does |
|-------|-------|-------------|
| 1 — JWT | Auth middleware | Verifies token signature; extracts role. Tampered tokens rejected. |
| 2 — Allowlist | `ROLE_ACCESS` dict | Maps role → permitted collections. Cross-dept queries denied before retrieval. |
| 3 — Qdrant filter | Vector search | `{ collection: { $in: allowed } }` — unauthorized vectors physically excluded. |

---

## RAG Pipeline

### Ingestion (runs once per document)

```
File placed in data/<collection>/  OR  uploaded via Admin UI
  → Parse      Docling (PDF/DOCX) · csv.DictReader (CSV)
  → Chunk      ~500 tokens, 50-token overlap
  → Embed      all-MiniLM-L6-v2 → 384-dim vector
  → Store      Qdrant point: { vector, text, filename, collection, page }
  → Update     MySQL document status = 'completed'
```

### Query (runs on every user question)

```
User question
  1. JWT validated          → role extracted
  2. Rate limit             → max 10 req/min/user
  3. PII detection          → regex (email, phone, SSN)
  4. Abuse detection        → regex + LLM classifier
  5. Prompt injection guard → regex + LLM classifier
  6. Off-topic filter       → regex + LLM classifier
  7. Semantic routing       → classify into finance / engineering /
                               hr / marketing / general route
  8. RBAC intersection      → allowed = role_access ∩ route_collections
                               if user can't access dept → DENIED
  9. Qdrant search          → filter { collection: $in allowed }, top-5 chunks
 10. Groq LLM               → generate answer from chunks + question
     ↓
  Answer + source citations returned to frontend
```

> **Guardrails run before the LLM.** Blocked queries never reach Groq — saving cost and preventing misuse.

---

## Role-Based Access Control

| Role          | Accessible Collections |
| ------------  |------------------------|
| `employee`    | general |
| `finance`     | general, finance |
| `engineering` | general, engineering |
| `marketing`   | general, marketing |
| `hr`          | general, hr |
| `c_level`     | all |

RBAC is enforced at **3 independent layers**: JWT signature → collection allowlist → Qdrant payload filter.

---

## Frontend Pages

| Page | Route | Who can access |
|---|---|---|
| Login | `/login` | Everyone |
| Chat | `/chat` | All authenticated users |
| Admin Panel | `/admin` | `c_level` only |

Admin Panel tabs: **Users** (create / edit / delete) · **Documents** (upload / scan / ingest / delete) · **Analysis** (charts).

---

## Key API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| POST | `/auth/login/json` | Login → JWT |
| POST | `/chat` | Main RAG Q&A endpoint |
| POST | `/documents/upload` | Upload file to a collection (admin) |
| POST | `/documents/ingest` | Ingest DATA_DIR files into Qdrant (admin) |
| GET | `/admin/stats` | Usage analytics (admin) |
| POST | `/eval/run` | Run RAGAs evaluation (admin) |
| GET | `/docs` | Swagger UI — auto-generated |

---

## Prerequisites

| Service | How to run |
|---------|-----------|
| MySQL 8 | Install locally or via Docker |
| Qdrant | Docker (recommended — includes web dashboard) |
| Python 3.11+ | Required for backend |
| Node.js 18+ | Required for frontend |

---

## Qdrant Setup (Docker)

This project uses **Qdrant running in Docker** as the vector database.

### Start Qdrant container
```bash
docker run -d --name qdrant \
  -p 6333:6333 \
  -p 6334:6334 \
  -v qdrant_storage:/qdrant/storage \
  qdrant/qdrant
```

| Port | Purpose |
|------|---------|
| `6333` | REST API — used by the backend |
| `6334` | gRPC — optional |

### Verify it is running
```
http://localhost:6333
```
Expected response:
```json
{ "title": "qdrant - vector search engine", "version": "..." }
```

### Qdrant Web Dashboard
```
http://localhost:6333/dashboard
```
Visual UI to browse collections, points, payload, and run searches.

> If the dashboard shows a 404, your Docker image includes the UI — try refreshing.  
> Alternatively use the hosted UI at **https://ui.qdrant.tech** and connect to `http://localhost:6333`.

### Stop / restart Qdrant
```bash
docker stop qdrant      # stop
docker start qdrant     # start again (data is preserved in the volume)
docker rm qdrant        # remove container (keeps volume data)
```

### `.env` settings for Docker Qdrant
```
QDRANT_HOST=localhost
QDRANT_PORT=6333
```

> **Payload indexes** for RBAC fields (`collection`, `access_roles`, `document_id`, `text`) are created automatically on first backend startup.

---

## Quick Start

### 1. Start Qdrant (Docker)
```bash
docker start qdrant
# or first-time: docker run -d --name qdrant -p 6333:6333 -v qdrant_storage:/qdrant/storage qdrant/qdrant
```

### 2. Backend
```bash
cd backend
pip install -r requirements.txt
cp .env.example .env          # fill in DB credentials, GROQ_API_KEY, QDRANT_HOST=localhost
python scripts/seed_db.py     # seed default users (admin: eve_ceo)
uvicorn app.main:app --reload
# → http://localhost:8000  |  Swagger: http://localhost:8000/docs
```

### 3. Frontend
```bash
cd frontend
npm install
npm run dev
# → http://localhost:3000
```

### OR — use the start scripts (auto setup + launch)

```bash
# Windows Explorer double-click:
start.bat

# PowerShell:
.\start.ps1
```

Both scripts handle venv creation, pip install, .env check, DB seed (skipped if already done), npm install, and launching both servers.

> Stop servers by closing the two opened terminal windows.

### 4. Add Documents
1. Place files in `data/finance/`, `data/hr/`, etc.  
   **or** login as `c_level` → Admin → Documents → **Upload File**
2. Click **Ingest All** to embed and store vectors in Qdrant.

---

## Environment Variables (`backend/.env`)

```
# MySQL
DB_HOST=localhost
DB_PORT=3306
DB_USER=root
DB_PASSWORD=your_password
DB_NAME=finbot

# Qdrant (Docker)
QDRANT_HOST=localhost
QDRANT_PORT=6333

# Groq LLM
GROQ_API_KEY=your_groq_key

# JWT
SECRET_KEY=change-this-in-production
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=480

# App
APP_ENV=development
DEBUG=True
CORS_ORIGINS=["http://localhost:3000"]
```
