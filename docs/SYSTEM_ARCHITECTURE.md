# System Architecture

## 1. High-Level Architecture

The platform follows a clean, decoupled **Client–API–Database–Agent** architecture:

```mermaid
flowchart TB
    subgraph Client["Frontend (Vercel - React + TS + Vite + Tailwind)"]
        UI["Dark-First Campus UI"]
        SBClient["Supabase JS Client (Auth + Direct Storage Upload)"]
    end

    subgraph Backend["Backend (Render / Cloud Run - Python + FastAPI)"]
        API["REST API + JWT Auth Middleware"]
        BG["FastAPI BackgroundTasks"]
        LG["LangGraph Orchestrator"]
        Scoring["Deterministic Weighted Scorer"]
    end

    subgraph AI["AI & Observability"]
        Gemini["Google Gemini API (Vision, Text, Embeddings)"]
        LangSmith["LangSmith Tracing"]
    end

    subgraph Data["Supabase (Managed Postgres)"]
        Auth["Supabase Auth"]
        DB["PostgreSQL + pgvector + RLS"]
        Storage["Supabase Storage (item-images bucket)"]
    end

    UI -->|"Auth & Image Upload"| SBClient
    SBClient <-->|"JWT & Signed/Auth Upload"| Auth
    SBClient -->|"Upload Images"| Storage
    UI -->|"REST API (Bearer JWT)"| API
    API -->|"Verify JWT & Read/Write"| DB
    API -->|"Trigger Async Workflow"| BG
    BG --> LG
    LG --> Scoring
    LG <-->|"Structured JSON & Embeddings"| Gemini
    LG -->|"Traces"| LangSmith
    LG -->|"Service Role Read/Write"| DB
    Storage -->|"Fetch Image Bytes/URL"| LG
```

## 2. Frontend / Backend Boundaries

| Responsibility | Owner | Rationale |
| :--- | :--- | :--- |
| User signup, login, session refresh | **Frontend** (Supabase Auth) | Battle-tested JWT auth without custom password handling |
| Image upload to storage | **Frontend** → Supabase Storage | Avoids proxying large binary files through FastAPI |
| Report submission, listing, filtering | **Backend** (FastAPI) | Validates payloads, enforces business rules, triggers AI workflows |
| Cross-user matching & pgvector search | **Backend** (FastAPI + Service Role) | RLS isolates user rows; matching requires comparing across all users |
| Gemini API calls & LangGraph execution | **Backend** (FastAPI) | Keeps `GEMINI_API_KEY` secret and enforces deterministic guards |
| Admin moderation & handover approval | **Backend** (FastAPI) | Verifies `role == 'admin'` from `profiles` before sensitive mutations |

## 3. Multi-Agent Orchestration Architecture

Because Lost & Found cases span **multiple asynchronous user actions** (report submission → verification Q&A → admin handover), we implement **three event-driven LangGraph workflows** sharing a common PostgreSQL persistence layer rather than one long-lived in-memory graph:

```mermaid
flowchart LR
    A["New Lost/Found Report"] -->|"Workflow 1"| D["Detective Agent Graph"]
    D -->|"Creates potential_matches"| DB[(PostgreSQL)]
    D -->|"Triggers notification"| R["Recovery Agent Graph"]

    C["Claimant Starts Verification"] -->|"Workflow 2a"| I1["Investigation Agent: Generate Questions"]
    I1 -->|"Saves verification_questions"| DB

    U["Claimant Submits Answers"] -->|"Workflow 2b"| I2["Investigation Agent: Evaluate Claim"]
    I2 -->|"Updates verification_sessions"| DB
    I2 -->|"Triggers notification"| R

    AD["Admin Approves / Rejects"] -->|"Workflow 3"| R
    R -->|"Updates recovery_records & audit"| DB
```

### Why Three Bounded Graphs?
1. **Resilience**: Server restarts on Render/Cloud Run never lose in-flight investigations because state lives in PostgreSQL (`potential_matches`, `verification_sessions`, `recovery_records`).
2. **Traceability**: Each user-triggered or system-triggered invocation produces a clean, self-contained LangSmith trace and `agent_execution_logs` entry.
3. **Human-in-the-Loop (HITL)**: Administrative approval is a hard database/API checkpoint, not a fragile prompt instruction.

## 4. Storage & Image Pipeline

1. User selects up to 3 images in the React frontend (client-side validation: JPEG/PNG/WebP, max 5 MB each).
2. Frontend uploads directly to Supabase Storage bucket `item-images/{user_id}/{report_id}/{uuid}.{ext}`.
3. Frontend sends the storage path(s) in the `POST /api/reports/lost` or `POST /api/reports/found` request.
4. Backend creates the report + `item_images` rows, returns `201 Created`, and schedules `intake_and_match_graph` in `BackgroundTasks`.
5. Detective Agent downloads image bytes via Supabase Storage (using service role or signed URL), strips EXIF metadata if needed, and sends them to Gemini Vision for structured attribute extraction.

