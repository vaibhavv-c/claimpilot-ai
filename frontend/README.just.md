# ClaimPilot AI — Frontend `justfile` Guide

This directory includes a cross-platform `justfile` for running, linting, and building the React + Vite frontend on **macOS (Apple Silicon & Intel)**, **Linux**, and **Windows (native PowerShell)**.

All filesystem operations use Node.js one-liners instead of Unix-only commands so the recipes behave identically across operating systems.

## Prerequisites

- **Node.js 18+ (20+ recommended)** and **npm**
- **[`just`](https://github.com/casey/just)** command runner

### Installing `just`

- **macOS (Homebrew):** `brew install just`
- **Windows (Winget):** `winget install Casey.Just`
- **Linux / Cargo:** `cargo install just`

## First-Time Setup

```bash
cd frontend
just setup
just doctor
just dev
```

`just setup` installs dependencies via `npm ci` when `package-lock.json` is present and copies `.env.example` to `.env` **only if `.env` does not already exist**.

## Recipes Reference

| Command | Purpose |
| --- | --- |
| `just` | List all available commands |
| `just doctor` | Diagnose OS, Node.js version, lockfile, `node_modules`, and `.env` |
| `just setup` | Safe first-time setup (`install` + `.env` bootstrap) |
| `just install` | Reproducible install via `npm ci` (falls back to `npm install` if no lockfile) |
| `just dev` | Start Vite dev server (`http://127.0.0.1:5173`) |
| `just build` | Build production bundle locally into `dist/` |
| `just preview` | Preview the local production build |
| `just test` | Reports honestly that no frontend test script is configured (never fakes a pass) |
| `just lint` | Run ESLint (`npm run lint`) |
| `just format` | Reports honestly if Prettier is not configured |
| `just clean` | Remove `dist/` and `node_modules/.vite` **only** |
| `just reinstall` | Delete `node_modules` and reinstall cleanly from `package-lock.json` |
| `just check` | Run `just lint` followed by `just build` |
| `just update` | Show outdated packages without modifying `package-lock.json` |

## Safe Cleanup Guarantee

`just clean` and `just reinstall` **never** delete `.env`, source files under `src/`, or `package-lock.json`.

## Platform Limitations

- Verification in this session was performed on macOS. Native Windows PowerShell and Linux execution should be tested directly on those platforms.
