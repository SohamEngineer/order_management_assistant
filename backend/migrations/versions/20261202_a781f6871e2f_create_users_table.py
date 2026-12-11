"""create users table

Revision ID: a781f6871e2f
Revises: 0001
Create Date: 2026-12-02 23:21:09.595543
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a781f6871e2f"
down_revision: str | Sequence[str] | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # MariaDB refreshes updated_at on every UPDATE. SQLite (used by the tests) has no
    # ON UPDATE clause, so it only gets the insert default. MariaDB DDL is unchanged.
    is_mariadb = op.get_context().dialect.name in ("mysql", "mariadb")
    updated_at_default = (
        "CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP" if is_mariadb else "CURRENT_TIMESTAMP"
    )

    op.create_table(
        "users",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("phone", sa.String(15), nullable=True),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column(
            "role",
            sa.Enum("CUSTOMER", "ADMIN", name="user_role"),
            nullable=False,
            server_default="CUSTOMER",
        ),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text(updated_at_default),
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email"),
        sa.UniqueConstraint("phone"),
        mysql_engine="InnoDB",
    )


def downgrade() -> None:
    op.drop_table("users")
