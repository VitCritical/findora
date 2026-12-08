# The Lost & Found Detective

An AI-powered, multi-agent Lost & Found investigation platform built for the **PromptWars Hackathon**.

Instead of a passive CRUD board, **The Lost & Found Detective** uses three specialized LangGraph agents powered by **Google Gemini** and **Supabase pgvector** to extract multimodal evidence, discover potential matches with explainable weighted scoring, conduct privacy-preserving ownership verification, and coordinate human-approved item recovery.

## Architecture Highlights

- **Frontend**: React + TypeScript + Tailwind CSS + Vite (Dark-first campus UI)
- **Backend**: Python + FastAPI + LangGraph
- **AI & Multimodal**: Google Gemini API (`google-genai`: `gemini-2.5-flash` + `gemini-embedding-001`)
- **Database & Auth**: Supabase (PostgreSQL + `pgvector` + Supabase Auth + Supabase Storage + RLS)
- **Observability**: LangSmith

## Repository Structure

```text
lost-found-detective/
├── frontend/          # React + TypeScript + Vite + Tailwind UI
├── backend/           # FastAPI + LangGraph multi-agent backend
├── supabase/          # PostgreSQL + pgvector SQL migrations
├── docs/              # Architecture, DB schema, agent design, and roadmap
├── CURRENT_PROGRESS.md
├── .env.example
├── .gitignore
└── README.md
```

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

## Hackathon Constraints

- Single branch: `main`
- Public GitHub repository < 10 MB
- No `node_modules`, datasets, binaries, uploaded images, or secrets committed

