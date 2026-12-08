# Technical Decisions Log

This document records key architectural decisions, alternatives considered, and technical rationale.

## TD-01: Google `google-genai` SDK + `gemini-2.5-flash`
- **Decision**: Use the official `google-genai` Python SDK with `gemini-2.5-flash` for multimodal attribute extraction, question generation, and answer evaluation, and `gemini-embedding-001` (768-dim) for vector embeddings.
- **Rationale**: `google-generativeai` is legacy; `google-genai` natively supports Pydantic `response_schema` structured outputs and unified multimodal + embedding APIs. `gemini-2.5-flash` provides low latency and generous hackathon quota.

## TD-02: No CLIP / Local Vision Models
- **Decision**: Do not use CLIP or local PyTorch/transformers models.
- **Rationale**: Local ML weights (600 MB–1.5 GB) exceed lightweight PaaS memory limits (Render 512 MB) and risk repository bloat. Gemini Vision + structured attribute extraction + text embeddings achieves higher explainability and OCR/brand recognition with zero local model footprint.

## TD-03: Three Bounded Event-Driven LangGraph Workflows
- **Decision**: Model Detective, Investigation, and Recovery as three bounded LangGraph state machines persisted to PostgreSQL rather than a single long-lived suspended graph.
- **Rationale**: Lost & found cases span hours or days between report submission, claimant answers, and admin approval. Database-backed state is immune to server restarts and easier to debug in LangSmith.

## TD-04: Separate `lost_reports` and `found_reports` Tables
- **Decision**: Use two symmetric tables (`lost_reports`, `found_reports`) instead of one `reports` table.
- **Rationale**: Enforces strict foreign-key integrity on `potential_matches(lost_report_id, found_report_id)` at the database level so lost reports can only match found reports.

## TD-05: FastAPI `BackgroundTasks` Instead of Redis/Celery
- **Decision**: Use FastAPI's built-in `BackgroundTasks` for asynchronous Detective Agent execution.
- **Rationale**: Avoids adding Redis/Celery infrastructure while keeping report submission fast and non-blocking for hackathon/campus scale.

## TD-06: Backend Service-Role Mediation for Cross-User & Private Data
- **Decision**: Keep `SUPABASE_SERVICE_ROLE_KEY` exclusively on FastAPI; use it for cross-user matching and private-attribute verification while stripping sensitive fields before returning responses to clients.
- **Rationale**: Supabase RLS isolates users from each other's rows, which is great for direct client queries but prevents a user's browser from searching across all other users' reports or reading hidden verification hints.

