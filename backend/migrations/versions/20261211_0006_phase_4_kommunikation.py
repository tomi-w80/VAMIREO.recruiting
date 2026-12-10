"""Phase 4: Vorstellungsgespräche, Kalenderdatei als Anhang, Eintrittsdatum (0.4.0)

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-11 01:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Stand 0.4.0 (eingefroren; app.models.applications.TASK_TYPES)
TASK_TYPES = (
    "eingang_pruefen",
    "fachbereich_sichten",
    "wiedervorlage",
    "freigabe_einladung",
    "freigabe_absage",
    "widerspruch_klaeren",
    "versand_fehlgeschlagen",
    "beteiligung",
    "loeschsperre_pruefen",
    "dokument_pruefung_fehlgeschlagen",
    "unterlagen_ausstehend",
    "abschliessende_entscheidung",
)


def upgrade() -> None:
    op.create_table(
        "interviews",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("application_id", sa.UUID(), nullable=False),
        sa.Column("status", sa.String(length=15), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("duration_minutes", sa.Integer(), nullable=True),
        sa.Column("location", sa.String(length=300), nullable=False),
        sa.Column("video_url", sa.String(length=500), nullable=True),
        sa.Column("contact_name", sa.String(length=200), nullable=True),
        sa.Column("participant_user_ids", postgresql.ARRAY(sa.UUID()), nullable=False),
        sa.Column("ics_uid", sa.String(length=200), nullable=False),
        sa.Column("ics_sequence", sa.Integer(), nullable=False),
        sa.Column("invitation_pending", sa.Boolean(), nullable=False),
        sa.Column("result", sa.String(length=10), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("recorded_by", sa.UUID(), nullable=True),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancel_reason", sa.Text(), nullable=True),
        sa.Column("created_by", sa.UUID(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.CheckConstraint("status IN ('geplant', 'durchgefuehrt', 'abgesagt')", name=op.f("ck_interviews_status")),
        sa.CheckConstraint(
            "result IS NULL OR result IN ('positiv', 'negativ', 'offen')", name=op.f("ck_interviews_result")
        ),
        sa.CheckConstraint(
            "duration_minutes IS NULL OR duration_minutes BETWEEN 5 AND 480", name=op.f("ck_interviews_duration")
        ),
        sa.ForeignKeyConstraint(
            ["application_id"],
            ["applications.id"],
            name=op.f("fk_interviews_application_id_applications"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["recorded_by"], ["users.id"], name=op.f("fk_interviews_recorded_by_users"), ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["created_by"], ["users.id"], name=op.f("fk_interviews_created_by_users"), ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_interviews")),
        sa.UniqueConstraint("ics_uid", name=op.f("uq_interviews_ics_uid")),
    )
    op.create_index(op.f("ix_interviews_application_id"), "interviews", ["application_id"], unique=False)
    op.create_index(
        "ix_interviews_starts_at",
        "interviews",
        ["starts_at"],
        unique=False,
        postgresql_where=sa.text("status = 'geplant'"),
    )
    op.add_column("applications", sa.Column("start_date", sa.Date(), nullable=True))
    op.add_column("email_messages", sa.Column("ics_content", sa.Text(), nullable=True))
    op.drop_constraint(op.f("ck_tasks_type"), "tasks", type_="check")
    op.create_check_constraint("type", "tasks", "type IN (" + ", ".join(f"'{t}'" for t in TASK_TYPES) + ")")


def downgrade() -> None:
    # Migrationen sind vorwärtsgerichtet; ein Rückweg erfolgt über die Datensicherung (docs/UPDATE.md).
    raise NotImplementedError("Downgrade wird nicht unterstützt.")
