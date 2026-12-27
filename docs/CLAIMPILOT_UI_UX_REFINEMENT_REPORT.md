# ClaimPilot AI — UI/UX Refinement, Theme Consistency & Critical Bug Fix Report

Date: 2026-12-26  
Status: Local implementation complete (not pushed, not deployed)

---

## A. Files Modified

- `frontend/src/styles/theme.css`
- `frontend/src/styles/landing.css`
- `frontend/src/styles/app.css`
- `frontend/src/styles/auth.css`
- `frontend/src/index.css`
- `frontend/src/App.jsx`
- `frontend/src/components/common/Logo.jsx`
- `frontend/src/components/common/InteractiveRoadmap.jsx`
- `frontend/src/components/landing/CapabilitiesExplorer.jsx`
- `frontend/src/components/landing/HeroWorkflowPreview.jsx`
- `frontend/src/components/layout/PublicLayout.jsx`
- `frontend/src/components/invoice/InvoiceUploadStep.jsx`
- `frontend/src/components/invoice/VerifyDetailsStep.jsx`
- `frontend/src/components/assessment/DescribeIssueStep.jsx`
- `frontend/src/components/assessment/AssessmentResultsStep.jsx`
- `frontend/src/components/claim/PrepareClaimStep.jsx`
- `frontend/src/pages/LandingPage.jsx`
- `frontend/src/pages/PrivacyPage.jsx`
- `frontend/src/pages/SettingsPage.jsx`
- `frontend/src/pages/ClaimDetailPage.jsx`
- `frontend/src/pages/RegisterPage.jsx`
- `frontend/src/pages/LoginPage.jsx`
- `backend/app/routes/claim.py`
- `backend/app/routes/claims_v2.py`

## B. Existing Components Reused

- `WorkflowStepper`, `ConfirmModal`, `ThemeToggle`, `CommandPalette`, `AppLayout`, `PublicLayout`, `ClaimContext`, `AuthContext`, `ThemeContext`, `ToastContext`, `useDocumentMeta`, `useScrollReveal`, `isSafeExternalUrl`, `formatReportAsText`, `copyToClipboard`, and existing ReportLab PDF generation service.

## C. New Components Introduced

- `frontend/src/components/common/AuthErrorBoundary.jsx` — Lightweight React error boundary wrapping `/login` and `/register` so unexpected rendering errors show a safe recovery screen rather than closing or blanking the view.

## D. Privacy Policy Changes (Task 1)

- Rewrote **Storage and Retention** in `PrivacyPage.jsx` into six clear, scannable subsections accurately reflecting actual backend behaviour:
  1. What we store & why
  2. Uploaded invoices & supporting documents (validated/re-encoded images stored in protected Vault; guest uploads processed in memory only)
  3. Extracted invoice data, claim history & reports (report snapshot stored; PDF rendered dynamically on download)
  4. Temporary guest & processing data (120-min default guest TTL; 60-min default non-PII policy cache TTL)
  5. Retention duration & deletion (no automated expiry timer on registered accounts; manual deletion + JSON export in Settings)
  6. Operational limitations (no formal certification claimed; no application-level encryption at rest beyond host filesystem; ephemeral free-tier hosting caveat)
- **Removed the Contact Us section** from `PrivacyPage.jsx` and removed the `#contact` anchor link from `PublicLayout.jsx` footer so zero broken internal anchors remain.
- *Policy review flag:* Removing the Contact Us section leaves the Privacy Policy without a listed privacy contact channel. Add a real monitored email/contact channel before public commercial launch if required by applicable privacy laws (e.g. DPDP Act / GDPR).

## E. User-Facing Terminology Changes (Tasks 2 & 4)

- **SQLite → Database:** Removed all user-facing occurrences across `CapabilitiesExplorer.jsx`, `LandingPage.jsx`, `PrivacyPage.jsx`, and `SettingsPage.jsx`. Underlying SQLite engine, connection strings, file names, migrations, and ORM remain completely unchanged. Verified with `grep -rniE "sql\s*lite|sqlite" frontend/src` → **0 matches**.
- **11-Section PDF → Warranty Claim Report PDF:** Updated all user-facing labels across `HeroWorkflowPreview.jsx`, `CapabilitiesExplorer.jsx`, `InteractiveRoadmap.jsx`, `LandingPage.jsx`, `ClaimDetailPage.jsx`, `AssessmentResultsStep.jsx`, and `PrepareClaimStep.jsx`. Updated backend download filenames in `backend/app/routes/claim.py` and `backend/app/routes/claims_v2.py` to `Warranty_Claim_Report_<ClaimID>.pdf`. All 11 PDF report sections and generation logic remain untouched. Verified with `grep -rniE "11[- ]section|eleven[- ]section" frontend/src` → **0 matches**.

## F. Light Theme Design Token Changes & Dark Theme Preservation (Task 3)

- Implemented the **60-30-10 Cream / Navy / Coral** palette for **light theme only** in `frontend/src/styles/theme.css`:
  - **Cream (60%):** `--bg: #f4ede0`, `--bg-alt: #ece3d2`, `--surface: #faf6ee`, `--surface-subtle: #ede4d4`, `--surface-elevated: #fdfaf3`
  - **Navy (30%):** `--text: #14213d`, `--text-secondary: #3b4b6b`, `--text-muted: #596782`, `--sidebar-bg: #14213d`, `--brand-dark: #14213d`, `--border: #d8cebc`
  - **Coral (10%):** `--cta-bg: #ff6b5b`, `--cta-hover: #f25948`, `--cta-ink: #14213d` (Navy text on Coral for WCAG AA ~5.8:1 contrast), `--accent-secondary-text: #b83b2e` (accessible small text on cream)
- Updated `Logo.jsx` to render Navy/Cream/Coral in light mode and dark charcoal/lime in dark mode.
- **Dark theme confirmation:** The `[data-theme='dark']` colour palette (`#0b1210`, `#121c18`, `#c5f467`, `#5ee5ae`) is **preserved unchanged**.

## G. Generate Claim Theme Consistency Fixes (Task 5)

- Audited and removed **all** hardcoded hex colors from `frontend/src/components/assessment/`, `frontend/src/components/invoice/`, and `frontend/src/components/claim/` (verified via `grep` → **0 remaining hardcoded hex values**).
- Replaced fixed `#FAFBF8`, `#F4FBE4`, `#C7E092`, `#FFFFFF`, `#DDE8C8`, `#73796F`, `#E2E6DE`, `#FFFBEB`, `#FDE68A`, `#16834B`, `#2563EB`, `#DC2626`, `#B45309` with semantic theme tokens (`--surface`, `--surface-subtle`, `--agent-note-bg`, `--report-surface`, `--success`, `--warning`, `--error`, `--info`).
- Actual uploaded invoice images and PDF embeds are **never** inverted or recoloured.
- Switching themes updates every element immediately without restarting investigations or losing state.

## H. Generate Claim UI/UX Restructuring (Task 8)

Reorganised `AssessmentResultsStep.jsx` into a clear, progressive-disclosure hierarchy:
- **Section A — Claim Assessment Summary:** Single authoritative top summary with product/brand/ref/date, preliminary defect status, independent warranty window + timeline bar + `.ics` reminder, qualitative uncertainty note (no invented %), always-visible critical warning notice, and quick actions.
- **Section B — Key Findings:** Shows 4 scannable factual findings initially (`Show all` toggle for additional items); verified facts, exclusions, and uncertainties distinguished via icon + label + colour.
- **Section C — Missing Documents & Recommended Actions:** Interactive evidence checklist, numbered next steps, and retrieved support channels (hidden if empty).
- **Section D — Evidence Workspace (Accordions):** All 8 groups (`Invoice Facts`, `Product Identification`, `Warranty Policy Evidence`, `Coverage Conditions`, `Potential Exclusions`, `Missing Information & Uncertainties`, `AI Interpretation`, `Additional Investigation Details`) rendered only when populated, **collapsed by default**, with `Expand All` / `Collapse All` controls and accessible `aria-expanded` / `aria-controls` attributes.
- **Section E — Retrieved Sources:** Presentation-layer deduplication of exact duplicate URLs, compact 2-line preview, domain instead of raw URL, verification badge distinguishing official vs. secondary/demo sources, expandable `View Details`, `Open Source`, and `View All Sources` toggle when `> 4` sources exist.
- **Section F — Report & Claim Actions:** Clean bottom action bar (`Edit Issue Details`, `Download Warranty Claim Report PDF`, `Prepare Claim Documents`).

## I. Navigation Transparency Implementation (Task 6)

- Light theme `.public-nav` and `.app-topbar` now use translucent cream (`rgba(244, 237, 224, 0.78)` / `rgba(244, 237, 224, 0.86)`) with `backdrop-filter: blur(18px) saturate(140%)`, `-webkit-backdrop-filter: blur(18px) saturate(140%)`, and subtle navy-tinted border (`rgba(20, 33, 61, 0.08)`).
- Added `@supports not (backdrop-filter: blur(1px))` opaque fallback using `var(--bg)`.
- Dark theme translucent navigation appearance preserved unchanged.

## J. Animation Timing & Performance Improvements (Task 7)

- Slowed and smoothed the Features scroll-driven transitions in `landing.css` and `CapabilitiesExplorer.jsx`:
  - Card transition duration: `880ms cubic-bezier(0.22, 1, 0.36, 1)`
  - Preview stage entrance: `950ms cubic-bezier(0.22, 1, 0.36, 1)` with `20px` vertical translation
  - Preview rows staggered reveal: `120ms` stagger interval (`animationDelay: 120 + rowIdx * 120ms`)
  - Progress bar interpolation: `460ms cubic-bezier(0.22, 1, 0.36, 1)`
- Uses GPU-friendly `transform` and `opacity` only; native document scrolling is untouched; respects `prefers-reduced-motion`.

## K. P0 Registration Email Input Crash Investigation (Task 9)

- **Code audit findings:**
  - Zero `window.close()` calls anywhere in `frontend/src`.
  - Zero `useEffect` loops, custom email regexes, or API calls triggered while typing into the email field.
  - Zero global keyboard listeners reacting to `a`, `aa`, or `aad` (`AppLayout`/`PublicLayout` only listen for `Cmd/Ctrl+K` and `Escape`, and are not mounted on `/register`).
- **Identified stability & browser-interaction risk factors:**
  1. The characters `aad` match the prefix of a saved user email address — on selected devices this activates native **browser autofill / password-manager inline popups** over the `type="email"` field.
  2. `.auth-card` used `animation: authEnter ... both` (retaining a GPU compositing/stacking context layer after entrance), which can conflict with native autofill popups on certain Chromium/WebKit builds.
  3. Email/password fields lacked explicit `htmlFor`/`id`/`name` pairing and email inputs lacked `inputMode="email"`, `autoCapitalize="none"`, `spellCheck={false}`.
  4. Combined `form` object state triggered unnecessary cross-field re-renders on every keystroke.
  5. No React error boundary wrapped `/login` or `/register`.
- **Technical fixes applied (without blocking `"aad"` or weakening validation):**
  - Split `RegisterPage.jsx` into isolated primitive states (`fullName`, `email`, `password`, `confirmPassword`, `privacyAcknowledged`).
  - Paired all labels explicitly via `htmlFor`/`id`; added `name="email"`, `type="email"`, `autoComplete="email"`, `inputMode="email"`, `autoCapitalize="none"`, `spellCheck={false}` on both `RegisterPage.jsx` and `LoginPage.jsx`.
  - Changed `.auth-card` animation fill-mode from `both` to `backwards` so no permanent GPU transform layer remains after entrance.
  - Removed `aria-live="polite"` churn during email typing.
  - Added `AuthErrorBoundary` around `/login` and `/register`.
- **Testing & remaining limitation:**
  - **NOT REPRODUCED / NOT TESTED on physical affected devices:** Automated browser/Playwright/physical Android/iOS testing is not available in this sandboxed environment.
  - **Diagnostic checklist for the affected device:** Record device model, OS version, browser name & exact version, whether browser autofill or a password-manager extension (1Password, Bitwarden, Samsung Pass, etc.) is active, and whether the crash still occurs in Private/Incognito mode with extensions disabled.

## L. Regression Test Results

- **Backend `pytest -q`:** **PASSED** — `44 passed` in `1.46s` (8 upstream deprecation warnings from `google-genai`, `starlette.testclient`, and `alembic`).
- **Frontend `npm run lint`:** **PASSED** — `0 errors`, `4 warnings` (existing `react-refresh/only-export-components` warnings in context files).
- **Terminology & theme cleanup checks:** **PASSED** — 0 SQLite refs in `frontend/src`, 0 `11-Section` refs in `frontend/src`, 0 `#contact` refs in `frontend/src`, 0 hardcoded hex colors in claim workflow components.

## M. Production Build Results

- **Frontend `npm run build`:** **PASSED** — `✓ 1624 modules transformed`, built cleanly in `607ms` (`dist/index.html`, `index-B99A7rEe.css` 54.37 kB, `index-BBEdh30P.js` 265.09 kB, code-split chunks verified).

## N. Browser Visual Verification Results

- **BLOCKED / NOT TESTED:** Interactive Chrome remote debugging is unavailable in this environment, so live screenshots across desktop (1920px–1024px), tablet (912px–768px), and mobile (430px–320px) in both light and dark modes could not be captured automatically. Visual inspection should be done directly in your browser.

## O. Remaining Known Issues

1. Physical-device reproduction & cross-browser matrix verification (Chrome, Edge, Firefox, Safari, Android Chrome, iPhone Safari) of the `aad` signup email crash remains unverified without access to the affected device.
2. Removing the Contact Us section from `PrivacyPage.jsx` means no privacy contact address is currently displayed — add one before public commercial launch if required.
3. No automated frontend unit/E2E test runner (Vitest/Playwright) is configured.
4. Changes remain strictly local and **have not** been committed, pushed, or deployed.
