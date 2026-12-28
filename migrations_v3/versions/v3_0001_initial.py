"""Initial TRINETRA v3.0 normalized operational schema (18 tables across 9 domains).

Revision ID: v3_0001_initial
Revises:
Create Date: 2026-12-28
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

from shield_rca.v3.database.base import V3Base
import shield_rca.v3.database.models  # noqa: F401

revision = "v3_0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    V3Base.metadata.create_all(bind=bind, checkfirst=True)


def downgrade() -> None:
    bind = op.get_bind()
    V3Base.metadata.drop_all(bind=bind, checkfirst=True)
