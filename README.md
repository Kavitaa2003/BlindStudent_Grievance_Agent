# College Grievance AI Agent
**Voice-First Accessible Grievance System for Blind Students**

A grievance management system built to be operated primarily by voice, so a
blind or visually impaired student can submit, track, and manage college
grievances by talking to a locally-run AI agent — no cloud AI API required.

```
Student speaks → Speech-to-Text (browser) → Local AI Agent (Ollama) →
Agent Tool → MongoDB → Agent Response → Text-to-Speech (browser)
```

If the local LLM is unavailable, a rule-based fallback intent router keeps
core commands working fully offline.

---

## What's implemented in this build

- **Backend (FastAPI + MongoDB)**: JWT auth (student/officer/admin roles),
  grievance CRUD, notifications, file upload, WebSocket push notifications,
  full audit-safe service layer.
- **Approval workflow**: new student grievances wait in `SUBMITTED` for an
  admin decision; admins approve and assign an existing officer (or reject
  with a recorded reason); assigned officers move cases through review,
  progress, and resolution. All transitions are checked server-side and
  recorded in status history/audit records.
- **Anonymous submissions**: students choose anonymous or identified during
  the Agent submission flow. The backend retains the authenticated owner
  reference privately so students can track either type; Admin and Officer
  API responses omit that reference for every grievance, and omit names and
  emails for anonymous cases.
- **AI agent**: `LLMProvider` abstraction with an `OllamaProvider`
  implementation, a strict JSON tool-calling contract, a real tool registry
  (12 tools) that hits MongoDB through the same service layer as the REST
  API, per-conversation slot-filling memory, and mandatory confirmation
  before any mutating action (create/close/reopen a grievance, add a
  response).
- **Offline fallback**: a rule-based intent router (`fallback_router.py`)
  that recognizes natural phrasings without any LLM at all.
- **Frontend (React + Vite + Tailwind + Redux Toolkit/RTK Query)**: a
  conversation-first voice interface (`AgentInterface.jsx`) using the
  browser's SpeechRecognition and SpeechSynthesis APIs, with a typed-input
  fallback, accessibility settings, keyboard shortcuts (M/R/S/H), skip
  links, ARIA live regions, and a secondary visual dashboard.
- **Tests**: unit tests for the fallback router and tool registry
  (`backend/tests/`).
- **Seed data**: one demo student, officer, and admin with two sample
  grievances.

## Remaining limitations

Automated coverage is currently backend unit/service tests plus a production
frontend build; browser-level end-to-end tests and an audit-log viewing UI are
not included. Staff API DTOs redact anonymous account-linked fields and
attachment metadata, but free-form grievance text can still self-identify its
author, and infrastructure/database administrators can access stored records.

---

## Architecture

```
Browser (React)
   │  speech-to-text / text-to-speech (Web Speech API)
   ▼
FastAPI backend
   │  /api/agent/chat
   ▼
Agent orchestrator (app/agent/agent.py)
   │  LLM available? ──yes──> Ollama (local) ──JSON action──┐
   │        │no                                              │
   │        ▼                                                │
   │  Rule-based fallback router                             │
   │        │                                                │
   └────────┴──────────────► Tool Registry ◄──────────────────┘
                                   │
                          Service layer (auth/authorization)
                                   │
                                MongoDB
```

The LLM **never** touches MongoDB directly — it can only request one of the
12 registered tools, which are executed server-side against the
already-authenticated user.

---

## Local setup

### 1. Prerequisites

- Python 3.11+
- Node.js 18+
- MongoDB running locally (or a reachable URI)
- [Ollama](https://ollama.com) installed locally

### 2. Install a local model (one-time)

```bash
ollama pull llama3.2:3b
```

Any small Ollama model works — the model name is configurable via
`OLLAMA_MODEL` in `.env`, never hard-coded.

### 3. Backend

```bash
cd backend
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env            # edit if your Mongo/Ollama URLs differ

# make sure MongoDB is running, then seed demo data:
python seed_data.py

python -m uvicorn app.main:app --reload --port 8001
```

### 4. Frontend

```bash
cd frontend
npm install
npm.cmd run dev
```

Open the printed local URL (default `http://localhost:5173`). The Vite
development proxy sends API and WebSocket requests to `127.0.0.1:8001` by
default. Set `VITE_API_PROXY_TARGET` in the frontend environment to change
the backend URL.

### 5. Demo credentials (from seed_data.py)

| Role    | Email                | Password      |
|---------|-----------------------|---------------|
| Student | student@example.com  | Student@123   |
| Officer | officer@example.com  | Officer@123   |
| Admin   | admin@example.com    | Admin@123     |

The root URL opens the login page when no valid saved session exists. After
login, students go to the voice Agent, admins to `/admin`, and officers to
`/officer`. Public registration always creates a student account; elevated
roles must be provisioned by a trusted administrator. Admins assign each
approved case to a real officer account before it appears in that officer's
queue.

### Anonymous grievance privacy boundary

Anonymous grievances remain linked to the submitter's account by a private
server-side owner field so ownership checks and status tracking continue to
work. Admin and Officer responses do not contain that account ID, submitter
profile data, student-authored responses, status actor IDs, or attachment
metadata. This is application-level identity-field protection, **not absolute
anonymity**: infrastructure/database administrators can access stored data,
request timing or infrastructure logs may correlate a request with a session,
and a student may identify themselves in grievance prose or other content.
The current attachment subsystem is not linked to grievance records; staff
responses omit attachment metadata until secure ownership-aware attachment
delivery is implemented.

---

## Trying it out

1. Log in as the demo student.
2. On the Agent screen, click **🎤 Talk to Agent** (or type) and say:
   - *"I want to submit a grievance"* → choose *anonymous* or *identified*
     when asked, then confirm the grievance.
   - *"Show my grievances"* to view IDs, names, statuses, and submission type.
   - *"Show my pending grievances"*
   - *"Check G1024"*
3. Stop the Ollama service (`ollama stop` / kill the process) and repeat —
   the same commands still work through the offline fallback router.

---

## Environment variables (`backend/.env`)

See `backend/.env.example` for the full list. Nothing in this project
requires an OpenAI, Gemini, or Claude API key — `LLM_PROVIDER` only
supports local providers by design.

---

## Project structure

```
college-grievance-ai-agent/
├── backend/
│   ├── app/
│   │   ├── agent/        # agent.py, tools.py, tool_registry.py, prompts.py, memory.py, fallback_router.py
│   │   ├── ai/           # llm.py (LLMProvider + OllamaProvider)
│   │   ├── models/       # enums / document shape docs
│   │   ├── schemas/      # Pydantic request/response models
│   │   ├── routes/       # auth, grievances, notifications, agent, attachments, ws
│   │   ├── services/     # DB-backed business logic (shared by REST + agent)
│   │   ├── middleware/   # JWT auth
│   │   └── database/     # Mongo connection + indexes
│   ├── tests/
│   ├── seed_data.py
│   └── requirements.txt
├── frontend/
│   └── src/
│       ├── components/   # AgentInterface, Conversation, VoiceInput, TextToSpeech, ...
│       ├── pages/        # Login, Register, Dashboard
│       ├── hooks/        # useSpeechRecognition, useSpeechSynthesis
│       ├── redux/        # store, authSlice
│       ├── services/     # RTK Query api.js
│       └── accessibility/ # AccessibilityContext
└── README.md
```

## Running backend tests

```bash
cd backend
pip install pytest
pytest
```
