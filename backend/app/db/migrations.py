from __future__ import annotations

import logging
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect

from app.config import BACKEND_DIR, get_settings
from app.db.database import Base, get_engine
from app.db import models  # noqa: F401

logger = logging.getLogger("claimpilot.migrations")


def _build_alembic_config(database_url: str | None = None) -> Config:
    ini_path = BACKEND_DIR / "alembic.ini"
    cfg = Config(str(ini_path))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    url = database_url or get_settings().resolved_database_url
    cfg.set_main_option("sqlalchemy.url", url)
    return cfg


def backup_sqlite_db(database_url: str) -> Path | None:
    """Create a WAL-safe timestamped backup copy of an existing SQLite DB before migrating."""
    if not database_url.startswith("sqlite:///"):
        return None
    db_file = Path(database_url.replace("sqlite:///", "", 1))
    if not db_file.exists():
        return None
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup_path = db_file.with_name(f"{db_file.stem}.backup-{stamp}{db_file.suffix}")
    with sqlite3.connect(str(db_file)) as src_conn, sqlite3.connect(str(backup_path)) as dst_conn:
        src_conn.backup(dst_conn)
    return backup_path


def run_safe_migrations(database_url: str | None = None, *, create_backup: bool = False) -> str:
    """
    Safely verify existing schema compatibility and upgrade to Alembic head.
    Never drops or resets existing user data.
    """
    url = database_url or get_settings().resolved_database_url
    if create_backup:
        backup_sqlite_db(url)

    cfg = _build_alembic_config(url)
    from sqlalchemy import create_engine as _ce
    check_engine = get_engine() if database_url is None else _ce(url)
    try:
        insp = inspect(check_engine)
        tables = set(insp.get_table_names())
        expected = set(Base.metadata.tables.keys())
        if expected.issubset(tables) and "alembic_version" not in tables:
            logger.info("Existing populated schema verified compatible; stamping baseline revision.")
            command.stamp(cfg, "0001_initial_schema")
            return "stamped"
    finally:
        if database_url is not None:
            check_engine.dispose()

    command.upgrade(cfg, "head")
    return "upgraded"
