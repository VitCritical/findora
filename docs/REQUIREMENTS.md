# Functional & Non-Functional Requirements

## 1. Functional Requirements (FR)

### 1.1 Authentication & User Roles
- **FR-1.1**: Users can register and log in via Supabase Auth (Email/Password; OAuth optional).
- **FR-1.2**: Role-based access control supporting `user` (finder/claimant) and `admin` (moderator/staff) roles stored in `profiles`.

### 1.2 Item Reporting (Lost & Found)
- **FR-2.1**: Users can submit a **Lost Report** or **Found Report** with title, description, category, location name/zone, timestamp (`occurred_at`), and optional images (up to 3 per report).
- **FR-2.2**: Users can provide **private/hidden identifying details** (e.g., contents of a wallet, lockscreen image, serial number, engraving) that are **never** displayed publicly.
- **FR-2.3**: Images are uploaded to Supabase Storage via authenticated/signed flows, never stored in the Git repository.
- **FR-2.4**: Duplicate report detection warns users if they recently submitted a nearly identical report.

### 1.3 AI Intake & Autonomous Matching (Detective Agent)
- **FR-3.1**: Upon report submission, the backend asynchronously triggers the Detective Agent workflow.
- **FR-3.2**: Gemini Vision analyzes uploaded images to extract structured attributes (`category`, `primary_color`, `secondary_color`, `material`, `brand_model`, `distinctive_features`, `visible_text`).
- **FR-3.3**: A canonical normalized summary is embedded via Gemini Embeddings and stored in `pgvector`.
- **FR-3.4**: Hybrid search retrieves opposite-type candidate reports (`lost` ↔ `found`) using category/time/location filters + vector similarity.
- **FR-3.5**: A deterministic weighted scoring engine computes an explainable match breakdown (no fabricated probability percentages) and persists `potential_matches`.

### 1.4 Ownership Verification (Investigation Agent)
- **FR-4.1**: When a potential match is surfaced, the claimant can initiate an ownership verification session.
- **FR-4.2**: The Investigation Agent compares both reports, identifies hidden/private attributes, and generates 2–3 contextual verification questions without leaking secret details.
- **FR-4.3**: The claimant submits answers; the Investigation Agent evaluates them against ground-truth evidence and flags consistent, insufficient, or suspicious/contradictory claims.
- **FR-4.4**: The LLM **cannot** unilaterally authorize ownership; it produces a structured recommendation (`recommend_approve`, `needs_clarification`, `recommend_reject`, `escalate_dispute`).

### 1.5 Recovery & Notifications (Recovery Agent)
- **FR-5.1**: Users receive in-app notifications when potential matches are found, verification questions are ready, or recovery status changes.
- **FR-5.2**: Admin approval is required before transitioning a match to `approved_for_handover`.
- **FR-5.3**: Handover coordination tracks collection instructions, confirmation by admin/parties, and final `recovered` status.

### 1.6 Admin & Moderation Dashboard
- **FR-6.1**: Admins can view all reports, flagged/ambiguous matches, and pending verification sessions.
- **FR-6.2**: Admins can inspect the Investigation Agent's evidence comparison, claimant answers, and ground-truth private attributes side-by-side.
- **FR-6.3**: Admins can approve or reject ownership claims, resolve disputes, mark items as recovered, and view platform statistics.

---

## 2. Non-Functional Requirements (NFR)

- **NFR-1 (Security & Privacy)**: Zero exposure of `SUPABASE_SERVICE_ROLE_KEY` or `GEMINI_API_KEY` to the frontend. Strict isolation of private identifying attributes from unverified claimants.
- **NFR-2 (Prompt Injection Resistance)**: User descriptions and answers are treated as untrusted data, wrapped in delimiters, and validated against strict Pydantic schemas.
- **NFR-3 (Explainability)**: Every match score must include a human-readable breakdown of matching and conflicting attributes.
- **NFR-4 (Reliability & Idempotency)**: Agent workflows must handle Gemini API timeouts/rate limits with bounded retries and never enter infinite loops.
- **NFR-5 (Observability)**: LangSmith tracing + database `agent_execution_logs` for every agent run.
- **NFR-6 (Performance)**: API report creation returns immediately (`202 Accepted` or fast response) while heavy AI matching runs in FastAPI `BackgroundTasks`.
- **NFR-7 (Repository Hygiene)**: Total Git repo size < 10 MB, single `main` branch.

---

## 3. Priority Classification (Essential vs. Optional)

| Priority | Feature |
| :--- | :--- |
| **Essential (MVP)** | Auth, Lost/Found report CRUD, Supabase Storage upload, Detective Agent (Vision + pgvector + weighted match), Investigation Agent (question generation + answer evaluation), Admin approval & recovery tracking, In-app notifications, Dark-first UI |
| **High-Value Polish** | Duplicate report detection, LangSmith trace links in admin view, Dispute resolution workflow, Statistics dashboard |
| **Optional (Post-MVP)** | Email notifications (Resend/SMTP), Interactive campus map pin-drop, QR code handover pass |

---

## 4. Key Demo Scenarios (Hackathon Judging)

1. **Scenario 1: Blurry Photo + Partial Description Match**: User A loses a "black Sony headphones near Library 2nd floor"; User B finds "dark over-ear headphones with a red sticker" with a slightly dim photo. Detective Agent extracts attributes, matches them, and explains *why* they match despite incomplete text.
2. **Scenario 2: Privacy-Preserving Verification**: Two nearly identical black wallets are found. Investigation Agent asks about the *unlisted* contents/cards inside without revealing them. A false claimant guesses wrong and is flagged `suspicious`; the real owner answers accurately and is recommended for admin approval.
3. **Scenario 3: Conflicting Evidence & Human Review**: Location or timestamp differs slightly (e.g., item moved from Cafeteria to Main Gate). System flags the conflict transparently rather than hiding it, letting the admin make the final call.

---

## 5. Assumptions & Open Questions

- **Assumption 1**: Campus/event zones can be represented as structured location categories + free-text location details (no paid Google Maps API required initially).
- **Assumption 2**: FastAPI `BackgroundTasks` is sufficient for async matching at hackathon scale without introducing Redis/Celery.
- **Open Question 1**: Should finders be able to see claimant identities after admin approval, or should handovers happen through a central campus lost-and-found desk? (Recommended: Central desk / admin-mediated handover by default, with optional contact reveal).
- **Open Question 2**: Should `admin` role assignment be handled via a seed script / Supabase SQL for the demo account? (Recommended: Yes, plus an env-configured admin email allowlist for easy demo setup).

