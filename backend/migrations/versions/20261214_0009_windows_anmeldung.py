"""0.5.5: Windows-Anmeldung (Kerberos) – Schutz vor wiederverwendeten Anmeldetokens

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-14 09:00:00

Ein Kerberos-Anmeldetoken darf nur einmal angenommen werden. Gespeichert wird nur ein HMAC des Tokens
mit Zeitpunkt; Einträge werden nach 15 Minuten entfernt (Kerberos-Zeitfenster 5 Minuten).
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "kerberos_replay",
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("seen_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("token_hash", name=op.f("pk_kerberos_replay")),
    )
    op.create_index(op.f("ix_kerberos_replay_seen_at"), "kerberos_replay", ["seen_at"])


def downgrade() -> None:
    op.drop_index(op.f("ix_kerberos_replay_seen_at"), table_name="kerberos_replay")
    op.drop_table("kerberos_replay")
