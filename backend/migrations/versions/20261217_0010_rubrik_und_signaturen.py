"""0.5.6: Rubrik der Bewerbung (Bundesfreiwilligendienst) und Signaturen der Ansprechpartner

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-17 09:00:00

- `applications.rubric`: Rubrik, die die Personalabteilung einer Bewerbung zuordnet (z. B. „bfd“).
- `users.contact_signature`: Signatur einer Person als Ansprechpartner; füllt den öffentlich angezeigten
  Kontakt einer Stelle vor.
- `job_postings.contact_display`: auf 1000 Zeichen erweitert, damit eine mehrzeilige Signatur passt.
- Rolle „Personalabteilung“: Fachrecht `job.contact_signatures`.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0010"
down_revision: str | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("applications", sa.Column("rubric", sa.String(length=30), nullable=True))
    op.create_index(op.f("ix_applications_rubric"), "applications", ["rubric"], unique=False)
    op.add_column("users", sa.Column("contact_signature", sa.Text(), nullable=True))
    op.alter_column(
        "job_postings", "contact_display", type_=sa.String(length=1000), existing_type=sa.String(length=300)
    )
    _grant("personalabteilung", "job.contact_signatures", "Stellen", "Signaturen der Ansprechpartner pflegen")


def _grant(role: str, key: str, category: str, description: str) -> None:
    """Neues Fachrecht der bestehenden Standardrolle hinzufügen. Fehlt die Rolle, geschieht nichts."""
    bind = op.get_bind()
    bind.execute(
        sa.text(
            "INSERT INTO permissions (key, category, description, kind) VALUES (:k, :c, :d, 'object') "
            "ON CONFLICT (key) DO NOTHING"
        ),
        {"k": key, "c": category, "d": description},
    )
    bind.execute(
        sa.text(
            "INSERT INTO role_permissions (role_id, permission_key) "
            "SELECT id, :k FROM roles WHERE key = :r ON CONFLICT DO NOTHING"
        ),
        {"k": key, "r": role},
    )


def downgrade() -> None:
    # Migrationen sind vorwärtsgerichtet; ein Rückweg erfolgt über die Datensicherung (docs/UPDATE.md).
    raise NotImplementedError("Downgrade wird nicht unterstützt.")
