# KnowFlow AI

KnowFlow answers questions from company documents and calculates sales figures from uploaded spreadsheets.

Document answers include the file name and page they came from. If the documents you can access do not contain the answer, KnowFlow says so. Sales totals, averages, and trends are calculated in Python. A language model can explain those numbers, but it does not compute them.

## Run it locally

Python 3.12 and Node 22.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
copy .env.example .env
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

In another terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open http://127.0.0.1:5173. Sign in as the admin from `ADMIN_EMAIL` and `ADMIN_PASSWORD` (defaults are in `.env.example`). Employees use Request access and can sign in only after an admin approves them.

Sample files live in `sample_data/`. Upload `hr_policy.txt` on the Documents page and `sales_orders.csv` on the Sales page.

Health check: http://127.0.0.1:8000/api/health

API docs: http://127.0.0.1:8000/docs

## Language model

Document prose needs an OpenAI-compatible endpoint. Sales questions do not.

```
LLM_BASE_URL=http://localhost:11434/v1
LLM_API_KEY=
LLM_MODEL=llama3.2
```

For Ollama, the API key can be any non-empty placeholder if the server requires one. If these are unset, a document question returns HTTP 503 instead of a made-up answer. Questions with no matching text return a clear "not enough information" answer.

## Search

Each question is matched in two ways:

- BM25 keyword search over the chunks the user is allowed to read.
- A dense vector search in Qdrant.

The two ranked lists are merged with reciprocal rank fusion:

`score(chunk) = sum 1 / (60 + rank)`

Rank starts at 1. A chunk near the top of both lists wins. Set `RERANK_ENABLED=true` after installing `backend/requirements-embeddings.txt` to reorder the shortlist with a cross-encoder.

`EMBEDDING_BACKEND=hashing` is an offline feature-hash embedder, so the project runs without a large model download. It will miss paraphrases. `EMBEDDING_BACKEND=sentence_transformers` uses `BAAI/bge-small-en-v1.5` and is the one to use when you care about search quality.

Confidential documents are visible to admins only. Restricted documents are limited to the same department. That filter runs before any chunk is returned.

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | Process and database status |
| POST | `/api/auth/register` | Public requests wait for approval. An admin can add an active user |
| POST | `/api/auth/login` | Returns a bearer token |
| GET | `/api/auth/me` | Current user |
| POST | `/api/documents/upload` | PDF, DOCX, or TXT |
| GET | `/api/documents` | Documents you are allowed to see |
| DELETE | `/api/documents/{id}` | Asks an admin to approve deletion |
| POST | `/api/chat` | One turn of the assistant |
| GET | `/api/chat/history` | Your conversations only |
| POST | `/api/analytics/upload` | CSV or Excel |
| POST | `/api/analytics/analyze` | Revenue, average order value, products, months, outliers |
| GET | `/api/dashboard` | Counts for the signed-in user |

## Docker

Copy `.env.example` to `.env`, set `JWT_SECRET`, then:

```powershell
docker compose up --build
```

The site is on http://127.0.0.1:5173 and the API on port 8000. Compose runs Postgres, Redis, Qdrant, the API, and the web app. The container uses the hashing embedder so the image stays small. Switch `EMBEDDING_BACKEND` after installing the embeddings requirements if you want the neural model.

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

`backend/eval/questions.jsonl` holds cases for a real policy question, an unanswerable question, a vague follow-up, a confidential document, and a document that tries to give the model instructions. The tests check retrieval, access control, citations, and that those instructions are not treated as system orders.

## Limits

- Hashing search does not understand paraphrases.
- Keyword search is rebuilt in the API process. That is fine for a portfolio corpus, not for a large cluster.
- Cross-encoder reranking and sentence-transformer embeddings download models on first use and are off unless you install `backend/requirements-embeddings.txt`.
- Ragas is not bundled. The checked-in cases are deterministic so they run without an API key.
- Chat tokens are whatever the provider returns. There is no invented cost figure.
- Delete and reindex wait for an admin. The assistant will not delete files from a chat message.
- The login token is kept in session storage for the browser tab.
