# ClaimPilot AI — Hackathon Demonstration Guide

## Mode Selection

- **Live Mode:** Add valid `GEMINI_API_KEY` and `TAVILY_API_KEY` in `backend/.env` with `DEMO_MODE=false`. Real invoices are parsed by Gemini and live Indian manufacturer warranty pages are searched via Tavily.
- **Demo Mode (Zero-key backup):** Set `DEMO_MODE=true` in `backend/.env` and restart the backend. Every screen transparently displays `DEMO MODE` and synthetic fixtures are clearly labelled.

## Recommended 3-Minute Demo Sequence

1. **Overview Dashboard** (`http://127.0.0.1:5173`)
   - Highlight the dark-charcoal hero section, custom file-and-shield ClaimPilot wordmark, and live backend connection badge (`Backend connected` or `Connected · Demo Mode`).
   - Emphasize that ClaimPilot is structured and evidence-driven — not a generic chatbot.
2. **Start a Warranty Claim (Step 1 — Upload Invoice)**
   - Point out the pre-upload privacy notice and supported file constraints (PDF/JPG/PNG, max 10 MB).
   - Upload a real invoice (Live Mode) or click **Load Sample Demo Invoice** (Demo Mode) for the synthetic Samsung Galaxy S24 invoice.
3. **Verify Extracted Details (Step 2)**
   - Show the **multiple products selector** (handset vs. 25W adapter) and editable fields.
   - Highlight the notice: *"Please verify these details. AI-extracted information may contain errors."*
4. **Describe the Issue (Step 3)**
   - Click **Use example text** (battery drain symptom).
   - Point out the tri-state **Yes / No / Not sure** controls for damage, liquid, repair, and modification history.
   - Bonus talking point: try setting Physical Damage to **Not sure** to demonstrate how ClaimPilot honestly returns `INSUFFICIENT_INFORMATION` instead of assuming no damage.
5. **Assessment & Evidence Workspace (Step 5)** — *Primary Hackathon WOW Moment*
   - Walk through the **Preliminary Outcome** banner (`POTENTIALLY_ELIGIBLE`, `INSUFFICIENT_INFORMATION`, or `POTENTIALLY_NOT_COVERED`).
   - Show the deterministic **Warranty Validity Timeline** (`Asia/Kolkata`).
   - Spotlight the **4-lane Evidence Workspace** visibly separating Verified Invoice Facts, Manufacturer Policy Evidence, Preliminary AI Interpretation, and Missing Information.
   - Show the **Retrieved Sources** cards with traceable IDs and safe external links.
6. **Prepare Claim Documents (Step 6)**
   - Show the **Structured Claim Report** preview with **Copy Report** and **Print / Save PDF**.
   - Switch to **Email Draft**, generate a draft, toggle purpose between **Warranty Claim Request**, **Warranty Terms Clarification**, and **Authorised Inspection Request**, edit the body, and demonstrate **Copy Email**.
7. **Reset Flow**
   - Click **Start Over** to confirm session cleanup calls `DELETE /api/claim/{claim_id}`.
