"""create users

Revision ID: 0001
Revises:
Create Date: 2026-12-19
"""

from collections.abc import Sequence
from typing import Any

import sqlalchemy as sa
from alembic import op

revision: str = "0001"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# BIGINT in MariaDB. SQLite (used by the tests) only auto-increments INTEGER keys.
BigIntId = sa.BigInteger().with_variant(sa.Integer, "sqlite")


def pk() -> sa.Column[Any]:
    return sa.Column("id", BigIntId, primary_key=True)


def created_at() -> sa.Column[Any]:
    return sa.Column(
        "created_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")
    )


def updated_at() -> sa.Column[Any]:
    # MariaDB refreshes the value on every UPDATE; SQLite has no ON UPDATE clause.
    default = "CURRENT_TIMESTAMP"
    if op.get_context().dialect.name in ("mysql", "mariadb"):
        default += " ON UPDATE CURRENT_TIMESTAMP"
    return sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.text(default))


def upgrade() -> None:
    op.create_table(
        "users",
        pk(),
        sa.Column("full_name", sa.String(100), nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("phone", sa.String(20), nullable=True),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("role", sa.String(20), nullable=False, server_default="CUSTOMER"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("last_login_at", sa.DateTime(), nullable=True),
        created_at(),
        updated_at(),
        sa.CheckConstraint("role IN ('CUSTOMER', 'ADMIN')", name="role"),
        sa.UniqueConstraint("email"),
        mysql_engine="InnoDB",
    )


def downgrade() -> None:
    op.drop_table("users")
