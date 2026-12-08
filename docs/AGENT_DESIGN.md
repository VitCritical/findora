# Multi-Agent Architecture & Design

## 1. Agent Roles & Responsibilities

We use **three specialized, non-overlapping agents** orchestrated via **LangGraph (Python)** with strict Pydantic structured outputs (`with_structured_output` / Gemini `response_schema`).

### Agent 1: Detective Agent (Intake & Candidate Discovery)
- **Purpose**: Transform raw user reports and photos into structured evidence, generate semantic embeddings, discover opposite-type candidates, and compute explainable match scores.
- **Input Schema (`DetectiveInput`)**: `report_id: UUID`, `report_type: "lost" | "found"`
- **Tools / Nodes**:
  1. `fetch_report_and_images`: Loads report row + downloads image bytes from Supabase Storage.
  2. `extract_visual_and_text_attributes`: Calls Gemini Vision (`gemini-2.5-flash`) with a strict `ExtractedAttributes` Pydantic schema (`category`, `primary_color`, `secondary_color`, `material`, `brand_model`, `shape`, `distinctive_features[]`, `visible_text[]`, `image_quality`).
  3. `generate_canonical_embedding`: Builds a normalized text representation and calls Gemini Embeddings (`768`-dim).
  4. `hybrid_candidate_search`: Queries PostgreSQL (`pgvector` cosine similarity + category/time window pre-filter) for top 15 opposite-type open reports.
  5. `score_and_explain_candidates`: Runs the deterministic weighted scorer (`MATCHING_ENGINE.md`) and calls Gemini once per top candidate (score ≥ threshold) to write a concise `detective_explanation` highlighting matching and conflicting evidence.
  6. `persist_matches_and_log`: Writes `potential_matches` and `agent_execution_logs`.
- **Failure Conditions**: Gemini API timeout/429 → exponential backoff (max 3 retries); missing/corrupt image → fall back to text-only attribute extraction and record `image_quality: "unavailable"`.

### Agent 2: Investigation Agent (Evidence Evaluation & Ownership Verification)
- **Purpose**: Prevent false claims and information leakage by generating targeted ownership questions from *non-public* details and evaluating claimant answers objectively.
- **Input Schema (`InvestigationInput`)**:
  - Mode A (`generate_questions`): `match_id: UUID`, `claimant_id: UUID`
  - Mode B (`evaluate_answers`): `session_id: UUID`, `answers: list[AnswerSubmission]`
- **Tools / Nodes**:
  1. `load_match_evidence`: Fetches both `lost_report` and `found_report` (including `private_details` and `extracted_attributes`).
  2. `generate_verification_questions`: Identifies 2–3 distinguishing facts present in the *finder's* report/private notes/unshown image details that are **not** in the claimant's public view. Generates questions that test knowledge without hinting at the answer. Stores `expected_evidence_hint` internally.
  3. `evaluate_claimant_responses`: Compares each `claimant_answer` against `expected_evidence_hint` and full ground-truth evidence. Flags contradictions, vague guesses, or prompt-injection attempts.
  4. `determine_recommendation`: Outputs `InvestigationVerdict` (`recommended_approve`, `needs_info`, `suspicious`, `escalate_dispute`) with per-question verdicts.
- **Hard Guardrail**: The Investigation Agent **never** sets `status = 'admin_approved'` or authorizes physical handover. Only an authenticated `admin` user can approve.

### Agent 3: Recovery Agent (Notifications, Coordination & Audit)
- **Purpose**: Coordinate user notifications, manage `recovery_records` lifecycle, enforce human approval checkpoints, and maintain an immutable audit trail.
- **Input Schema (`RecoveryEventInput`)**: `event_type: "match_created" | "questions_ready" | "evaluation_completed" | "admin_decision" | "handover_completed"`, `match_id: UUID`, `actor_id: UUID | None`, `metadata: dict`
- **Tools / Nodes**:
  1. `validate_state_transition`: Deterministic state-machine check (e.g., cannot jump to `completed` without `approved_for_handover`).
  2. `create_notifications`: Inserts targeted `notifications` rows for the loser, finder, or admins.
  3. `update_recovery_record`: Appends structured event `{timestamp, actor, action, note}` to `recovery_records.audit_trail`.
- **Failure Conditions**: Invalid state transition → raise `InvalidStateTransitionError`, log to `agent_execution_logs`, and abort mutation.

---

## 2. LangGraph Workflow Diagram

```mermaid
stateDiagram-v2
    [*] --> Detective_Extract: New Report Submitted
    Detective_Extract --> Detective_Embed: Attributes Extracted
    Detective_Embed --> Detective_Search: Vector Stored
    Detective_Search --> Detective_Score: Candidates Retrieved
    Detective_Score --> Recovery_NotifyMatch: Score >= Threshold
    Detective_Score --> [*]: No Viable Candidates

    Recovery_NotifyMatch --> Investigation_GenQ: Claimant Initiates Claim
    Investigation_GenQ --> Awaiting_Claimant: Questions Saved
    Awaiting_Claimant --> Investigation_Eval: Claimant Submits Answers

    Investigation_Eval --> Recovery_EscalateAdmin: Recommended Approve / Suspicious
    Investigation_Eval --> Awaiting_Claimant: Needs More Info (max 2 attempts)

    Recovery_EscalateAdmin --> Admin_Review_Checkpoint: Human-in-the-Loop
    Admin_Review_Checkpoint --> Recovery_Approved: Admin Approves
    Admin_Review_Checkpoint --> Recovery_Rejected: Admin Rejects
    Recovery_Approved --> Recovery_Completed: Handover Confirmed
```

## 3. Shared Agent State (`TypedDict`)

Each LangGraph workflow uses a strongly typed state object (`DetectiveState`, `InvestigationState`, `RecoveryState`) with:
- `workflow_run_id: str` (UUID for correlation with `agent_execution_logs` & LangSmith)
- `errors: list[str]`
- `retry_count: int`
- Structured Pydantic sub-models for intermediate outputs.

