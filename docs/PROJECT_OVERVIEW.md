# Project Overview: The Lost & Found Detective

## 1. Vision & Problem Statement

Universities, campuses, transit hubs, and large events handle hundreds of lost and misplaced personal belongings—ID cards, electronics, wallets, keys, bags, and books. Traditional lost-and-found systems rely on manual spreadsheets, unsearchable photo dumps, or passive bulletin boards where owners must manually browse every entry and staff must manually verify claims.

**The Lost & Found Detective** is an AI-powered, agentic investigation platform that autonomously connects lost-item reports with found-item submissions by analyzing **images, natural-language descriptions, timestamps, and locations**, then conducting **privacy-preserving ownership verification** and **human-approved recovery coordination**.

Rather than a CRUD app with a chatbot bolted on, the platform operates as a structured digital detective agency:
- It extracts structured physical evidence from photos and text.
- It performs hybrid semantic + metadata candidate retrieval.
- It evaluates conflicting and corroborating evidence using explainable scoring.
- It generates contextual ownership verification questions without leaking confidential details.
- It enforces human-in-the-loop (HITL) approval before any sensitive handover occurs.

## 2. Target Users

1. **Losers (Claimants)**: Users who lost an item and want automated matching, status updates, and a clear verification flow to prove ownership.
2. **Finders**: Users who found an item and want to report it quickly (photo + location + time) without having to coordinate directly with strangers before ownership is verified.
3. **Administrators / Campus Staff**: Moderators who review verified or ambiguous claims, resolve disputes, approve physical handovers, and monitor recovery metrics.

## 3. Core Value Proposition

| Capability | Traditional Lost & Found | The Lost & Found Detective |
| :--- | :--- | :--- |
| **Intake** | Manual form fields, unindexed photos | Multimodal Gemini Vision extracts category, color, brand, material, and distinguishing marks |
| **Matching** | Manual keyword search or scrolling | Hybrid pgvector semantic search + metadata filtering + weighted explainable scoring |
| **Verification** | Ad-hoc emails or risky public descriptions | Automated Investigation Agent asks targeted questions based on *non-public* attributes |
| **Security** | Risk of false claims from public photos | Private attributes withheld; deterministic guards + mandatory admin approval for handover |
| **Auditability** | Informal notes | Full `agent_execution_logs` and `recovery_records` audit trail |

## 4. Hackathon Constraints & Guardrails

- **Solo Participation**: Architecture must be maintainable by one developer.
- **Repository Limits**: Public GitHub repo, single branch (`main`), clone URL ending in `.git`, total size **< 10 MB**.
- **Strict Exclusions**: No `node_modules`, datasets, model weights/binaries, uploaded user images, or secrets in Git.
- **Simplicity**: No Vertex AI, Pinecone, Redis, Kafka, or Kubernetes—Supabase (PostgreSQL + pgvector + Auth + Storage) and FastAPI + LangGraph provide everything needed.

