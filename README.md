# Job tracker

A FastAPI service with a Streamlit dashboard for tracking job applications.

## Project layout

```text
backend/                 FastAPI routes, authentication, schemas, and SQLite database
frontend/streamlit_app.py
                         Streamlit dashboard
tests/                   Backend regression tests
.streamlit/config.toml   Streamlit theme
requirements.txt         Runtime dependencies
```

The SQLite database is stored at `backend/job_tracker.db` by default. Set
`DATABASE_URL` in `.env` to use a different SQLAlchemy database URL.

## Setup

From the project root in PowerShell:

```powershell
py -m venv env
.\env\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Replace `SECRET_KEY` in `.env` with a long, randomly generated value before
running the API. Keep `.env` private; it is excluded from version control.

## Run locally

Start the backend in one terminal:

```powershell
.\env\Scripts\python.exe -m uvicorn backend.main:app --reload
```

Start the dashboard in a second terminal:

```powershell
.\env\Scripts\streamlit.exe run frontend\streamlit_app.py
```

The dashboard connects to `http://127.0.0.1:8000` by default. Override
`JOBTRACKER_API_URL` if the backend runs elsewhere.

## Deploy the API to Render

Create a Render Blueprint from this repository using `render.yaml`. For an
existing Render web service, use these settings:

- Root Directory: repository root (leave blank)
- Build Command: `pip install -r backend/requirements.txt`
- Start Command: `python -m uvicorn backend.main:app --host 0.0.0.0 --port $PORT`
- Environment Variable: `SECRET_KEY` set to a long, random value

The `backend.main` module must be started from the repository root because the
backend uses package-relative imports.

## Verify

```powershell
.\env\Scripts\python.exe -m unittest discover -s tests
```
