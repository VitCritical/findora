# FinDora — The Lost & Found Detective

An AI-powered, multi-agent Lost & Found investigation platform built for the **PromptWars Hackathon**.

Instead of a passive CRUD board, **The Lost & Found Detective** uses three specialized LangGraph agents powered by **Google Gemini** and **Supabase pgvector** to extract multimodal evidence, discover potential matches with explainable weighted scoring, conduct privacy-preserving ownership verification, and coordinate human-approved item recovery.

## Architecture Highlights

- **Frontend**: React + TypeScript + Tailwind CSS v4 + Vite (Dark-first campus UI)
- **Backend**: Python + FastAPI + LangGraph
- **AI & Multimodal**: Google Gemini API (`google-genai`: `gemini-2.5-flash` + `gemini-embedding-001`)
- **Database & Auth**: Supabase (PostgreSQL + `pgvector` + Supabase Auth + Supabase Storage + RLS)
- **Observability**: LangSmith

## Local Development

### 1. Environment Variables
Copy `.env.example` to `.env` in the repository root and fill in your Supabase and Google AI Studio keys:
- `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_JWT_SECRET`
- `GEMINI_API_KEY`, `ADMIN_EMAIL_ALLOWLIST`
- `VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY`, `VITE_API_BASE_URL=http://localhost:8000`

### 2. Database Setup
Run `supabase/migrations/001_initial_schema.sql` in your Supabase SQL Editor.

### 3. Run Backend
```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn app.main:app --reload --port 8000
```
Run backend tests:
```bash
cd backend && .venv/bin/pytest -v
```

### 4. Run Frontend
```bash
cd frontend
npm install
npm run dev
```

## Deployment

- **Backend (Render)**: Connect this repo using `render.yaml` (`rootDir: backend`). Set the secret env vars and `FRONTEND_ORIGIN` (your Vercel URL).
- **Frontend (Vercel)**: Import this repo with `Root Directory: frontend`, build command `npm run build`, output directory `dist`. `frontend/vercel.json` handles SPA routing.

## Documentation Index

- [Project Overview](docs/PROJECT_OVERVIEW.md)
- [Requirements](docs/REQUIREMENTS.md)
- [System Architecture](docs/SYSTEM_ARCHITECTURE.md)
- [Database Schema](docs/DATABASE_SCHEMA.md)
- [Agent Design](docs/AGENT_DESIGN.md)
- [Matching Engine](docs/MATCHING_ENGINE.md)
- [Security & Threat Model](docs/SECURITY.md)
- [Development Roadmap](docs/DEVELOPMENT_ROADMAP.md)
- [Technical Decisions](docs/TECHNICAL_DECISIONS.md)
