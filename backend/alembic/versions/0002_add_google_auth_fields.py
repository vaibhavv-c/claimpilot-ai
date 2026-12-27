"""Add Google Sign-In identity fields to users table (non-destructive).

Revision ID: 0002_add_google_auth_fields
Revises: 0001_initial_schema
Create Date: 2026-12-27
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy import inspect

revision = "0002_add_google_auth_fields"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = inspect(bind)
    if "users" not in insp.get_table_names():
        return
    cols = {c["name"] for c in insp.get_columns("users")}

    if "auth_provider" not in cols:
        op.add_column(
            "users",
            sa.Column("auth_provider", sa.String(length=20), nullable=False, server_default="local"),
        )
    if "google_sub" not in cols:
        op.add_column(
            "users",
            sa.Column("google_sub", sa.String(length=128), nullable=True),
        )
    if "email_verified" not in cols:
        op.add_column(
            "users",
            sa.Column("email_verified", sa.Boolean(), nullable=False, server_default=sa.false()),
        )
    if "avatar_url" not in cols:
        op.add_column(
            "users",
            sa.Column("avatar_url", sa.String(length=500), nullable=True),
        )

    indexes = {idx["name"] for idx in insp.get_indexes("users")}
    if "ix_users_google_sub" not in indexes:
        op.create_index("ix_users_google_sub", "users", ["google_sub"], unique=True)


def downgrade() -> None:
    # Safe no-op downgrade on SQLite to avoid rebuilding users table or losing account data.
    pass
