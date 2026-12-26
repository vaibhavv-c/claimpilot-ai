"""Initial ClaimPilot AI SQLite schema baseline.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-25
"""
from __future__ import annotations

from alembic import op
from sqlalchemy import inspect

from app.db.database import Base
from app.db import models  # noqa: F401

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create missing baseline tables non-destructively (preserves populated SQLite DBs)."""
    bind = op.get_bind()
    existing_tables = set(inspect(bind).get_table_names())
    missing = [
        table
        for name, table in Base.metadata.tables.items()
        if name not in existing_tables
    ]
    if missing:
        Base.metadata.create_all(bind=bind, tables=missing)


def downgrade() -> None:
    """Safe no-op downgrade on baseline to prevent accidental destruction of user data."""
    pass
