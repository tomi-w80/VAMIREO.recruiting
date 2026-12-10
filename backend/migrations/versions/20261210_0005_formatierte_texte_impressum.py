"""Formatierte Texte (WYSIWYG), Impressum, Kontaktdaten der Organisationseinheiten (0.3.1)

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-10 12:00:00
"""

import html
import re
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _plain_to_html(value: str | None) -> str | None:
    """Gleiche Umwandlung wie app.services.richtext.plain_to_html (hier eingefroren)."""
    if value is None:
        return None
    text = value.replace("\r\n", "\n").replace("\r", "\n").strip()
    if not text:
        return value
    paragraphs = [p for p in re.split(r"\n\s*\n", text) if p.strip()]
    return "".join("<p>" + html.escape(p.strip(), quote=False).replace("\n", "<br>") + "</p>" for p in paragraphs)


def upgrade() -> None:
    for name, length in (
        ("street", 300),
        ("postal_code", 20),
        ("city", 200),
        ("phone", 50),
        ("email", 254),
        ("website", 200),
    ):
        op.add_column("org_units", sa.Column(name, sa.String(length=length), nullable=True))

    # Datenschutzhinweise: veröffentlichte Fassungen bleiben unverändert und werden als "text" markiert.
    op.add_column(
        "privacy_notices",
        sa.Column("text_format", sa.String(length=10), nullable=False, server_default="text"),
    )
    op.alter_column("privacy_notices", "text_format", server_default=None)
    op.create_check_constraint(
        op.f("ck_privacy_notices_text_format"), "privacy_notices", "text_format IN ('text', 'html')"
    )
    op.drop_constraint(op.f("ck_privacy_notices_scope"), "privacy_notices", type_="check")
    op.create_check_constraint(
        op.f("ck_privacy_notices_scope"), "privacy_notices", "scope IN ('portal', 'manual', 'pool_consent', 'imprint')"
    )

    # Stellentexte und Motivationstexte: reiner Text -> gleichwertiges, maskiertes HTML.
    conn = op.get_bind()
    jobs = conn.execute(sa.text("SELECT id, description, requirements FROM job_postings")).all()
    for job_id, description, requirements in jobs:
        conn.execute(
            sa.text("UPDATE job_postings SET description = :d, requirements = :r WHERE id = :id"),
            {"d": _plain_to_html(description) or "", "r": _plain_to_html(requirements) or "", "id": job_id},
        )
    apps = conn.execute(sa.text("SELECT id, motivation_text FROM applications WHERE motivation_text IS NOT NULL")).all()
    for app_id, motivation in apps:
        conn.execute(
            sa.text("UPDATE applications SET motivation_text = :m WHERE id = :id"),
            {"m": _plain_to_html(motivation), "id": app_id},
        )


def downgrade() -> None:
    # Migrationen sind vorwärtsgerichtet; ein Rückweg erfolgt über die Datensicherung (docs/UPDATE.md).
    raise NotImplementedError("Downgrade wird nicht unterstützt.")
