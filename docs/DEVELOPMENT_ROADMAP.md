# Development Roadmap

Implementation is broken into **7 small, independently testable phases** following the resource-aware priority order.

## Phase 1: Repository, Supabase Schema & Backend Skeleton
- **Objective**: Set up monorepo structure, Git (`main` branch), Python FastAPI skeleton, and Supabase SQL migrations (tables, `pgvector`, RLS, storage bucket).
- **Files**: `.gitignore`, `.env.example`, `supabase/migrations/001_initial_schema.sql`, `backend/pyproject.toml` (or `requirements.txt`), `backend/app/main.py`, `backend/app/core/config.py`, `backend/app/core/auth.py`.
- **Dependencies**: Supabase project created, Google AI Studio API key obtained.
- **Verification**: `GET /health` returns `200 OK`; SQL migration applies cleanly in Supabase; RLS blocks unauthorized reads.

## Phase 2: Core Report CRUD & Image Upload
- **Objective**: Implement frontend & backend for Auth (Supabase Auth), Lost/Found report submission, image upload to Supabase Storage, and "My Reports" / "Browse Reports" views.
- **Files**: `backend/app/api/reports.py`, `backend/app/schemas/reports.py`, `frontend/` Vite + React + TS + Tailwind dark-first shell, auth pages, report form.
- **Verification**: User can sign up, upload an image, create a lost or found report, and view it in their dashboard without exposing `private_details` to other users.

## Phase 3: Detective Agent & Hybrid Matching Engine
- **Objective**: Build `services/gemini_service.py`, `services/matching_scorer.py`, and LangGraph `detective_graph.py`. Trigger asynchronously on report creation.
- **Files**: `backend/app/agents/detective_graph.py`, `backend/app/services/gemini_service.py`, `backend/app/services/matching_scorer.py`.
- **Testing**: Unit tests for `matching_scorer.py` (blurry image, location conflict, time decay) + integration test running Detective Agent on a sample lost/found pair.
- **Definition of Done**: Creating a matching lost & found pair automatically generates a `potential_matches` row with `score_breakdown` and `detective_explanation`.

## Phase 4: Investigation Agent & Ownership Verification
- **Objective**: Build LangGraph `investigation_graph.py` for question generation and answer evaluation, plus FastAPI `/api/verifications/*` endpoints and frontend Q&A UI.
- **Files**: `backend/app/agents/investigation_graph.py`, `backend/app/api/verifications.py`, frontend verification modal/page.
- **Testing**: Adversarial test ensuring `question_text` never leaks `private_details`; test honest claimant vs. dishonest claimant evaluation.

## Phase 5: Recovery Agent, Notifications & Admin Dashboard
- **Objective**: Build `recovery_graph.py`, notification endpoints, and Admin Moderation Dashboard (inspect evidence, approve/reject claims, manage disputes, mark recovered, view stats).
- **Files**: `backend/app/agents/recovery_graph.py`, `backend/app/api/admin.py`, `backend/app/api/notifications.py`, frontend Admin Dashboard & Notifications bell.
- **Testing**: End-to-end state machine test: `pending` → `verifying` → `recommended_approve` → `admin_approved` → `completed`.

## Phase 6: Security Hardening, Observability & Prompt Testing
- **Objective**: Enable LangSmith tracing, add rate-limiting/idempotency guards, duplicate report warning, and optional Promptfoo adversarial suite.
- **Files**: `backend/app/core/rate_limit.py`, `docs/` updates, `promptfoo/` (lightweight YAML config if used).
- **Testing**: Prompt injection tests against Investigation Agent; verify repo size < 10 MB.

## Phase 7: UI Polish, Deployment & Demo Readiness
- **Objective**: Polish dark-first campus UI, deploy frontend to Vercel and backend to Render/Cloud Run, seed clean demo scenarios, and verify live end-to-end flow.
- **Verification**: Full live walkthrough of all 3 judging scenarios on deployed URLs; `git status` clean on single `main` branch under 10 MB.

