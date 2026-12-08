# Database Schema & Security Design

## 1. Entity-Relationship Diagram

```mermaid
erDiagram
    profiles ||--o{ lost_reports : submits
    profiles ||--o{ found_reports : submits
    profiles ||--o{ notifications : receives
    profiles ||--o{ verification_sessions : claims

    lost_reports ||--o{ item_images : has
    found_reports ||--o{ item_images : has

    lost_reports ||--o{ potential_matches : "lost side"
    found_reports ||--o{ potential_matches : "found side"

    potential_matches ||--o{ verification_sessions : spawns
    verification_sessions ||--o{ verification_questions : contains
    potential_matches ||--o| recovery_records : tracks
    potential_matches ||--o{ agent_execution_logs : logs
```

## 2. Tables & Columns

> **Note on `pgvector`**: Enable `CREATE EXTENSION IF NOT EXISTS vector;` in Supabase. Embedding dimension is `768` (matching Gemini `text-embedding-004` / `gemini-embedding-001` with `output_dimensionality=768`).

### 2.1 `profiles`
- `id` (`uuid`, PK, FK → `auth.users.id` ON DELETE CASCADE)
- `email` (`text`, NOT NULL)
- `full_name` (`text`)
- `role` (`text`, NOT NULL, DEFAULT `'user'`, CHECK `role IN ('user', 'admin')`)
- `created_at` (`timestamptz`, DEFAULT `now()`)

### 2.2 `lost_reports` & `found_reports` (Separate tables or unified `reports`?)
**Architectural Decision**: We use **two symmetric tables (`lost_reports`, `found_reports`)** *or* a single `reports` table with `report_type` (`'lost' | 'found'`).
Wait—let's evaluate critically:
- With a **unified `item_reports` table** (`report_type CHECK (report_type IN ('lost', 'found'))`), `item_images` needs only one FK (`report_id`), vector search queries one table filtered by `report_type != current.report_type`, and duplicate detection is a single query.
- However, the prompt specifically suggests `lost_reports` and `found_reports`. Having separate `lost_reports` and `found_reports` makes `potential_matches` FKs (`lost_report_id`, `found_report_id`) strictly typed at the DB level so a lost item can *never* accidentally match another lost item!
- **Decision**: Use **`lost_reports` and `found_reports`** for strict relational integrity on `potential_matches`, and have `item_images` use `report_type` + `report_id` (or nullable FKs `lost_report_id`, `found_report_id` with a `CHECK` constraint ensuring exactly one is non-null). That gives us strict FK integrity everywhere!

**Shared Columns for `lost_reports` and `found_reports`**:
- `id` (`uuid`, PK, DEFAULT `gen_random_uuid()`)
- `user_id` (`uuid`, NOT NULL, FK → `profiles.id`)
- `title` (`text`, NOT NULL)
- `description` (`text`, NOT NULL)
- `private_details` (`text`) — **Confidential**: never returned in public/claimant endpoints!
- `category` (`text`, NOT NULL) — e.g. `electronics`, `wallet_id`, `keys`, `bags`, `accessories`, `books`, `clothing`, `other`
- `location_zone` (`text`, NOT NULL) — standardized campus/event zone
- `location_detail` (`text`) — specific room/spot
- `occurred_at` (`timestamptz`, NOT NULL)
- `extracted_attributes` (`jsonb`, DEFAULT `'{}'::jsonb`) — Gemini Vision + text structured output
- `canonical_summary` (`text`) — normalized text used for embedding
- `embedding` (`vector(768)`) — pgvector embedding
- `status` (`text`, NOT NULL, DEFAULT `'open'`, CHECK `status IN ('open', 'matched', 'in_verification', 'recovered', 'closed')`)
- `created_at` (`timestamptz`, DEFAULT `now()`)
- `updated_at` (`timestamptz`, DEFAULT `now()`)

### 2.3 `item_images`
- `id` (`uuid`, PK, DEFAULT `gen_random_uuid()`)
- `lost_report_id` (`uuid`, FK → `lost_reports.id` ON DELETE CASCADE)
- `found_report_id` (`uuid`, FK → `found_reports.id` ON DELETE CASCADE)
- `storage_path` (`text`, NOT NULL)
- `vision_analysis` (`jsonb`, DEFAULT `'{}'::jsonb`)
- `created_at` (`timestamptz`, DEFAULT `now()`)
- **Constraint**: `CHECK ((lost_report_id IS NOT NULL AND found_report_id IS NULL) OR (lost_report_id IS NULL AND found_report_id IS NOT NULL))`

### 2.4 `potential_matches`
- `id` (`uuid`, PK, DEFAULT `gen_random_uuid()`)
- `lost_report_id` (`uuid`, NOT NULL, FK → `lost_reports.id` ON DELETE CASCADE)
- `found_report_id` (`uuid`, NOT NULL, FK → `found_reports.id` ON DELETE CASCADE)
- `match_score` (`numeric(5,4)`, NOT NULL) — deterministic weighted score `0.0000`–`1.0000`
- `score_breakdown` (`jsonb`, NOT NULL) — attribute, semantic, location, time sub-scores + matching/conflicting evidence
- `detective_explanation` (`text`, NOT NULL)
- `status` (`text`, NOT NULL, DEFAULT `'pending'`, CHECK `status IN ('pending', 'verifying', 'verified', 'rejected', 'disputed', 'recovered')`)
- `created_at` (`timestamptz`, DEFAULT `now()`)
- **Unique Constraint**: `UNIQUE (lost_report_id, found_report_id)`

### 2.5 `verification_sessions`
- `id` (`uuid`, PK, DEFAULT `gen_random_uuid()`)
- `match_id` (`uuid`, NOT NULL, FK → `potential_matches.id` ON DELETE CASCADE)
- `claimant_id` (`uuid`, NOT NULL, FK → `profiles.id`)
- `status` (`text`, NOT NULL, DEFAULT `'awaiting_answers'`, CHECK `status IN ('awaiting_answers', 'under_review', 'recommended_approve', 'needs_info', 'suspicious', 'admin_approved', 'admin_rejected')`)
- `agent_assessment` (`jsonb`, DEFAULT `'{}'::jsonb`)
- `attempt_count` (`int`, NOT NULL, DEFAULT `1`)
- `created_at` (`timestamptz`, DEFAULT `now()`)
- `updated_at` (`timestamptz`, DEFAULT `now()`)

### 2.6 `verification_questions`
- `id` (`uuid`, PK, DEFAULT `gen_random_uuid()`)
- `session_id` (`uuid`, NOT NULL, FK → `verification_sessions.id` ON DELETE CASCADE)
- `question_index` (`int`, NOT NULL)
- `question_text` (`text`, NOT NULL)
- `expected_evidence_hint` (`text`, NOT NULL) — **Internal only**, never sent to claimant
- `claimant_answer` (`text`)
- `evaluation_result` (`jsonb`) — `{ "verdict": "consistent|inconsistent|vague", "reasoning": "..." }`
- `answered_at` (`timestamptz`)

### 2.7 `recovery_records`
- `id` (`uuid`, PK, DEFAULT `gen_random_uuid()`)
- `match_id` (`uuid`, NOT NULL, UNIQUE, FK → `potential_matches.id` ON DELETE CASCADE)
- `approved_by` (`uuid`, FK → `profiles.id`)
- `handover_method` (`text`, DEFAULT `'campus_desk'`)
- `handover_instructions` (`text`)
- `status` (`text`, NOT NULL, DEFAULT `'pending_approval'`, CHECK `status IN ('pending_approval', 'approved_for_handover', 'completed', 'cancelled', 'disputed')`)
- `audit_trail` (`jsonb`, NOT NULL, DEFAULT `'[]'::jsonb`)
- `completed_at` (`timestamptz`)
- `created_at` (`timestamptz`, DEFAULT `now()`)

### 2.8 `notifications`
- `id` (`uuid`, PK, DEFAULT `gen_random_uuid()`)
- `user_id` (`uuid`, NOT NULL, FK → `profiles.id` ON DELETE CASCADE)
- `match_id` (`uuid`, FK → `potential_matches.id` ON DELETE SET NULL)
- `type` (`text`, NOT NULL) — e.g. `match_found`, `questions_ready`, `claim_approved`, `claim_rejected`, `handover_ready`
- `title` (`text`, NOT NULL)
- `message` (`text`, NOT NULL)
- `is_read` (`boolean`, NOT NULL, DEFAULT `false`)
- `created_at` (`timestamptz`, DEFAULT `now()`)

### 2.9 `agent_execution_logs`
- `id` (`uuid`, PK, DEFAULT `gen_random_uuid()`)
- `agent_name` (`text`, NOT NULL) — `'detective' | 'investigation' | 'recovery'`
- `workflow_run_id` (`text`, NOT NULL)
- `report_id` (`uuid`)
- `match_id` (`uuid`)
- `status` (`text`, NOT NULL) — `'started' | 'completed' | 'failed'`
- `input_summary` (`jsonb`)
- `output_summary` (`jsonb`)
- `error_message` (`text`)
- `duration_ms` (`int`)
- `created_at` (`timestamptz`, DEFAULT `now()`)

## 3. Indexes & Vector Search

- `CREATE INDEX idx_lost_reports_embedding ON lost_reports USING hnsw (embedding vector_cosine_ops);`
- `CREATE INDEX idx_found_reports_embedding ON found_reports USING hnsw (embedding vector_cosine_ops);`
- Composite B-tree indexes on `(status, category, occurred_at)` for both report tables.
- `CREATE INDEX idx_notifications_user_unread ON notifications (user_id, is_read, created_at DESC);`

## 4. Row Level Security (RLS) & Storage Policies

- **RLS Enabled on ALL tables**.
- Users can `SELECT` / `INSERT` / `UPDATE` only their own `lost_reports`, `found_reports`, `notifications`, and `verification_sessions` (where `claimant_id = auth.uid()`).
- **Crucial Privacy Rule**: `verification_questions.expected_evidence_hint` and `found_reports.private_details` are **never** exposed to non-owner/non-admin users via Supabase client; all cross-user match views and verification Q&A go through FastAPI endpoints that strip confidential fields.
- **Supabase Storage (`item-images` bucket)**:
  - Authenticated users can upload to `item-images/{auth.uid()}/*`.
  - Bucket is **private**; FastAPI generates short-lived signed URLs only for authorized viewers (report owner, admin, or redacted/approved match view).

