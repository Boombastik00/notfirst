"""password credentials for local auth

Revision ID: 0014
Revises: 0013
Create Date: 2026-12-04

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0014"
down_revision: str | None = "0013"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # вход по email и паролю: своя система авторизации без внешних сервисов
    # хэш хранится только для записей provider='local'
    op.add_column(
        "auth_identities",
        sa.Column("password_hash", sa.String(255), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("auth_identities", "password_hash")
