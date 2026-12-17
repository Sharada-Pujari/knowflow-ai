# KnowFlow AI

Answers questions from company documents, with citations, and calculates sales numbers from uploaded spreadsheets.

The API is just getting started. The only endpoint right now is a health check.

## Run

Use Python 3.12 from the project folder.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000/api/health

Copy `.env.example` to `.env` if you want local settings. Do not commit `.env`.
