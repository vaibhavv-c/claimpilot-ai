# ClaimPilot AI — Backend `justfile` Guide

This directory includes a cross-platform `justfile` for running and maintaining the FastAPI backend on **macOS (Apple Silicon & Intel)**, **Linux**, and **Windows (native PowerShell)**.

## Prerequisites

- **Python 3.11+** (tested on Python 3.14 locally on macOS)
- **[`just`](https://github.com/casey/just)** command runner

### Installing `just`

- **macOS (Homebrew):** `brew install just`
- **Windows (Winget):** `winget install Casey.Just`
- **Linux / Cargo:** `cargo install just` (or your distro package manager)

## First-Time Setup

```bash
cd backend
just setup
just doctor
```

`just setup` creates `.venv`, installs `requirements.txt`, and copies `.env.example` to `.env` **only if `.env` does not already exist** (never overwrites existing API credentials).

Add your keys to `backend/.env` (`GEMINI_API_KEY` and `TAVILY_API_KEY`) or set `DEMO_MODE=true`.

## Recipes Reference

| Command | Purpose |
| --- | --- |
| `just` | List all available commands |
| `just doctor` | Diagnose OS, Python version, `.venv`, `.env`, `tzdata`, and key packages |
| `just setup` | Safe first-time setup (venv + install + `.env` bootstrap) |
| `just venv` | Create `.venv` if missing |
| `just install` | Install declared packages from `requirements.txt` |
| `just run` | Start FastAPI server (`127.0.0.1:8000`) |
| `just dev` | Start FastAPI server with `--reload` |
| `just check` | Byte-compile `app` & `tests`, verify `Asia/Kolkata`, and construct FastAPI app |
| `just test` | Run `pytest -q` |
| `just lint` | Run `ruff check` if installed, otherwise syntax compileall check |
| `just format` | Run `ruff format` if installed (no-op otherwise) |
| `just clean` | Remove `__pycache__`, `.pytest_cache`, `.ruff_cache` **only** |
| `just reset-env` | Recreate `.venv` safely (preserves `.env`, `data/`, and source code) |
| `just reinstall` | Recreate `.venv` and reinstall `requirements.txt` |
| `just update` | List outdated dependencies safely (`pip list --outdated`) |
| `just migrate` | Back up SQLite DB and apply safe non-destructive Alembic migrations |

## Windows `tzdata` Resolution

Python's standard library `zoneinfo.ZoneInfo("Asia/Kolkata")` relies on the OS IANA timezone database. Windows does not ship one by default, which previously caused `ZoneInfoNotFoundError`.

`tzdata>=2024.1` is now explicitly declared in `backend/requirements.txt`, so `just install` installs it automatically on Windows, macOS, and Linux.

## Safe Cleanup Guarantee

`just clean` and `just reset-env` **never** delete:
- `data/claimpilot.db` (SQLite database)
- `data/vault/` (uploaded user documents)
- `.env` (API credentials)
- Generated PDF reports or source code

## Platform Limitations

- Live end-to-end verification in this session was performed on macOS. Native Windows PowerShell and Linux execution should be validated directly on those platforms.
