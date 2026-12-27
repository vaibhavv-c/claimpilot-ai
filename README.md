# ClaimPilot AI

**Warranty claims, without the guesswork.**

ClaimPilot AI is an autonomous, India-focused consumer warranty research and claim preparation agent built for **AI Agent Hackathon 2026 (Cosmicraft Labs — Open Innovation)**.

It turns a purchase invoice and a natural-language issue description into an evidence-backed warranty assessment, a print-friendly A4 PDF claim report (Sections A–G with bundled Unicode fonts), an editable email draft with intelligent issue validation, and a persistent Digital Product Passport.

> **Important:** ClaimPilot AI provides preliminary, evidence-based warranty research and claim preparation assistance — not legal advice or a guaranteed approval prediction. Final eligibility is always decided by the manufacturer or authorised warranty provider following inspection.

---

## Problem Statement

Consumers frequently abandon potentially valid warranty claims because:
- Purchase invoices and warranty cards are scattered across emails and folders.
- Manufacturer warranty policies vary by brand, model, component, and region.
- Determining whether a specific symptom is covered vs. excluded takes manual research.
- Writing a structured, evidence-backed support email is tedious.

## Proposed Solution

A unified four-stage claim journey powered by a modular 8-tool AI agent:

**Upload Invoice → Verify Details → Analyse Warranty → Generate Claim**

Every assessment clearly separates:
1. **Verified documentary facts** (invoice fields confirmed by the user)
2. **User-reported circumstances** (symptoms, damage, repair, modification history)
3. **Retrieved official policy evidence** (numbered citations from live Tavily search)
4. **AI interpretation & missing evidence** (Gemini reasoning with strict ID validation)

---

## AI Agent Architecture

The modular orchestrator lives under `backend/app/agents/`:

- `orchestrator.py` — Bounded adaptive loop with live progress traces, branching, cancellation, and retries.
- `state.py` — Structured step templates, missing-field audit, invoice facts, and evidence checklist.
- `decisions.py` — Deterministic duration extraction, support channel extraction, source ranking, and demo fixtures.
- `validation.py` — Pydantic AI output schemas, fake-probability scrubber, and evidence-ID verification.

### 8 Specialised Tools
1. **Invoice Intelligence** — Multimodal Gemini extraction (`PDF`/`JPG`/`PNG`) with null-preserving schemas.
2. **Product Identity Resolution** — Detects missing brand/model and pauses for targeted clarification (Scenario C).
3. **Deterministic Warranty Calculator** — Calendar-aware Python date arithmetic in `Asia/Kolkata` (`tzdata`).
4. **Live Warranty Research** — PII-free Tavily queries prioritising official Indian manufacturer domains, backed by a singleflight public policy cache (`policy_cache.py`).
5. **Source Verification** — Ranks official vs. secondary domains, checks regional path applicability, and detects conflicting durations.
6. **Coverage & Exclusion Assessment** — Grounds Gemini reasoning strictly in retrieved evidence IDs; strips fabricated references and percentages.
7. **Evidence Auditor** — Produces completeness checklists and extracts only retrieved official support links.
8. **Claim Package Generator** — Exports a print-friendly A4 ReportLab PDF (Sections A–G using bundled Bitstream Vera TTF fonts) with clickable `View Source` citations, editable email drafts (`warranty_claim`, `warranty_clarification`, `inspection_request`, `rejection_followup`) guarded by backend issue validation, and safe `mailto:` / Gmail Compose / `.eml` export helpers.

---

## Key Features

- **Digital Product Passport & Unified Claim Workflow** — Register products once with masked serials, Vault documents, service history, and `.ics` expiry reminders. Both `New Claim` and `Product Passport → Start Claim` share the same unified workflow, reusing existing invoices with zero duplicate extraction or document storage.
- **Document Vault** — Stores *validated, re-encoded* image bytes outside public static directories with authenticated download endpoints and compensating cleanup on DB errors.
- **Authentication, Cross-Tab Sync & Isolation** — Argon2id password hashing, SHA-256-hashed session tokens in `HttpOnly` cookies, CSRF protection, `BroadcastChannel`/`storage` cross-tab logout & expiry sync, `visibilitychange` revalidation, and strict ownership checks on every query.
- **Guest Demo Mode** — Minimal no-sidebar temporary session for instant judge testing without signup; stops explicitly for user confirmation before clicking **Analyse Warranty**.
- **Product-Context AI & Reliability** — Detects product/service context (e.g., headphones, washing machine, laptop, consulting service) to tailor clarification questions and downgrade unrelated policy pages. Includes centralized capped exponential backoff retries, `GEMINI_FALLBACK_MODEL` switching, and research checkpointing.
- **Claim Lifecycle & Rejection Assist** — 11 lifecycle states separating system events from user-recorded updates, plus manual manufacturer response analysis with editable reply fields, `Copy Reply`, and `Compose Email`.
- **Modern Accessible UI** — React 18 + Vite 6, 8-point design tokens (`theme.css`), Soft Ivory (`#F7F8F2`) / Midnight Black (`#0B0B0C`) / Lime Green (`#C6F432`) light theme plus preserved dark theme, dynamic themed report preview (independent of white-page PDF export), collapsible source cards, live `IssueTextarea` character counters, compact segmented agent trace, and OS-aware `⌘ K` / `Ctrl K` command palette.

---

## Technology Stack

- **Frontend:** React 18, Vite 6, React Router, Lucide React, CSS custom properties (desktop-first responsive)
- **Backend:** Python 3.11+, FastAPI, Uvicorn, Pydantic v2, SQLAlchemy 2, Alembic, ReportLab, Pillow, PyPDF, Argon2id, `tzdata`
- **AI & Search:** Official Google GenAI SDK (`google-genai`) & Tavily Python SDK (`tavily-python`)
- **Database & Storage:** SQLite (WAL mode) + protected local/persistent disk vault

---

## Local Development Setup

Both `frontend/` and `backend/` include cross-platform `justfile` helpers (macOS, Linux, Windows PowerShell). See `backend/README.just.md` and `frontend/README.just.md` for details.

### Backend
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate   # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env        # Windows PowerShell: Copy-Item .env.example .env
# Add GEMINI_API_KEY and TAVILY_API_KEY in backend/.env (or set DEMO_MODE=true)
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### Frontend
```bash
cd frontend
npm ci
cp .env.example .env        # Windows PowerShell: Copy-Item .env.example .env
npm run dev -- --host 127.0.0.1 --port 5173
```

Open http://127.0.0.1:5173 (API docs: http://127.0.0.1:8000/docs).

---

## Environment Variables

### Backend (`backend/.env.example`)
| Variable | Purpose |
| --- | --- |
| `GEMINI_API_KEY` | Google Gemini API key (backend secret only) |
| `GEMINI_MODEL` | Primary Gemini model ID (default: `gemini-3.5-flash-lite`) |
| `GEMINI_FALLBACK_MODEL` | Lighter fallback Gemini model for eligible retry failures (default: `gemini-2.5-flash-lite`) |
| `TAVILY_API_KEY` | Tavily Search API key (backend secret only) |
| `APP_ENV` | `development` or `production` |
| `DEMO_MODE` | `true` for labelled synthetic fixtures without external keys |
| `ALLOWED_ORIGINS` | Comma-separated CORS allowlist (include your Vercel URL in prod) |
| `PERSISTENT_DATA_DIR` | Base durable dir for `claimpilot.db` & `vault/` (e.g. `/var/data` on Render) |
| `DATABASE_URL` | Optional SQLAlchemy URL override |
| `UPLOAD_STORAGE_DIR` | Optional vault directory override |
| `COOKIE_SECURE` | Set `true` on HTTPS production |
| `COOKIE_SAMESITE` | `lax` (default with Vercel `/api` proxy) or `none` |

### Frontend (`frontend/.env.example`)
| Variable | Purpose |
| --- | --- |
| `VITE_API_BASE_URL` | Leave **empty** in production when using `vercel.json` `/api/*` rewrite proxy |

**Never** place `GEMINI_API_KEY` or `TAVILY_API_KEY` in any `VITE_*` variable.

---

## Production Deployment (Render + Vercel)

### 1. Backend on Render (`render.yaml`)
1. Connect your GitHub repository to Render (**New → Blueprint**).
2. `render.yaml` configures:
   - Root directory: `backend`
   - Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - Health check: `/api/health`
   - Persistent disk mounted at `/var/data` with `PERSISTENT_DATA_DIR=/var/data` (keeps SQLite + uploaded Vault documents durable across restarts & redeploys)
3. Set secret env vars in Render dashboard: `GEMINI_API_KEY`, `TAVILY_API_KEY`, and `ALLOWED_ORIGINS` (your Vercel URL).

> **Note on Render Persistence Cost:** Render's free web service tier uses an ephemeral filesystem (data resets on restart/redeploy). Persistent Disks require a paid Starter Web Service (~$7/month + 1 GB disk ~$0.25/month).

### 2. Frontend on Vercel (`frontend/vercel.json`)
1. Import the same GitHub repository in Vercel.
2. Set **Root Directory** to `frontend`.
3. Update the `destination` URL in `frontend/vercel.json` to match your deployed Render service URL (`https://<your-render-service>.onrender.com/api/:path*`).
4. Leave `VITE_API_BASE_URL` empty so `/api/*` requests proxy same-origin — keeping `HttpOnly` + `SameSite=Lax` auth cookies first-party in all browsers.

### Automatic Future Deployments & Rollback
1. Make and test changes locally (`pytest` + `npm run lint && npm run build`).
2. `git add . && git commit -m "Describe change" && git push origin main`.
3. Render and Vercel automatically rebuild and redeploy while preserving `/var/data` and keeping the same public URLs.
4. **Rollback:** Revert in Git (`git revert <commit> && git push`) or promote a previous deploy from the Render/Vercel dashboard.

---

## Testing

```bash
cd backend && .venv/bin/pytest -q
cd frontend && npm run lint && npm run build
```

---

## 3-Minute Hackathon Demo Guide
1. **Landing Page (20s):** Highlight Hero, theme toggle (Light/Dark), 4-stage roadmap, scroll-driven feature stack, and animated footer wordmark.
2. **Guest Mode (40s):** Click **Try a sample**, upload or load the synthetic Samsung Galaxy S24 invoice, verify details, describe battery drain.
3. **Live Agent Workspace (60s):** Watch the 8-tool agent run real Tavily searches & source verification with live status updates.
4. **Assessment & Claim Package (40s):** Show separated Warranty Window vs. Coverage, download the 11-section A4 PDF report, and edit the email draft.
5. **Product Passport & Persistence (20s):** Log in to show saved products, Vault reuse, expiry reminders, and rejection recovery.

---

## Team
Built for **AI Agent Hackathon 2026** (Cosmicraft Labs — Open Innovation).

## Known Limitations
- SQLite is single-writer and local to the mounted disk; migrate to Postgres + object storage for high-concurrency multi-region production.
- Live policy search retrieves current webpages/snippets, which may differ from historical purchase-date terms.
- Formal Terms & Conditions copy and public contact email are not finalised in this hackathon build.
- Frontend automated component/E2E tests (Vitest/Playwright) are not yet configured.
