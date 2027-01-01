"""Extend prescriptions for AI drafting, review, and audit metadata.

Revision ID: b7c1d2e3f456
Revises: a8bf604ec9b1
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "b7c1d2e3f456"
down_revision: Union[str, Sequence[str], None] = "a8bf604ec9b1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("ALTER TYPE prescription_status ADD VALUE IF NOT EXISTS 'under_review'")
    op.execute("ALTER TYPE prescription_status ADD VALUE IF NOT EXISTS 'rejected'")

    op.add_column("prescriptions", sa.Column("approved_by_user_id", sa.Integer(), nullable=True))
    op.add_column("prescriptions", sa.Column("rejected_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("prescriptions", sa.Column("rejected_by_user_id", sa.Integer(), nullable=True))
    op.add_column("prescriptions", sa.Column("rejection_reason", sa.Text(), nullable=True))
    op.add_column("prescriptions", sa.Column("source_transcript_id", sa.Integer(), nullable=True))
    op.add_column("prescriptions", sa.Column("source_soap_note_id", sa.Integer(), nullable=True))
    op.add_column(
        "prescriptions",
        sa.Column("original_ai_data", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.add_column(
        "prescriptions",
        sa.Column("corrected_data", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.add_column("prescriptions", sa.Column("model_name", sa.String(length=100), nullable=True))
    op.add_column(
        "prescriptions",
        sa.Column("generation_status", sa.String(length=20), server_default="completed", nullable=False),
    )
    op.add_column("prescriptions", sa.Column("generation_error", sa.Text(), nullable=True))
    op.add_column(
        "prescriptions",
        sa.Column("is_outdated", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )

    op.add_column("prescription_items", sa.Column("source_text", sa.Text(), nullable=True))
    op.add_column(
        "prescription_items",
        sa.Column("missing_fields", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.add_column("prescription_items", sa.Column("confidence", sa.Float(), nullable=True))
    op.alter_column("prescription_items", "medicine_name", existing_type=sa.String(length=200), nullable=True)
    op.alter_column("prescription_items", "dosage", existing_type=sa.String(length=100), nullable=True)
    op.alter_column("prescription_items", "frequency", existing_type=sa.String(length=100), nullable=True)

    op.create_foreign_key(
        "fk_prescriptions_approved_by_user_id_users",
        "prescriptions",
        "users",
        ["approved_by_user_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_prescriptions_rejected_by_user_id_users",
        "prescriptions",
        "users",
        ["rejected_by_user_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_prescriptions_source_transcript_id_transcripts",
        "prescriptions",
        "transcripts",
        ["source_transcript_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "fk_prescriptions_source_soap_note_id_clinical_notes",
        "prescriptions",
        "clinical_notes",
        ["source_soap_note_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_index(op.f("ix_prescriptions_approved_by_user_id"), "prescriptions", ["approved_by_user_id"], unique=False)
    op.create_index(op.f("ix_prescriptions_rejected_by_user_id"), "prescriptions", ["rejected_by_user_id"], unique=False)
    op.create_index(op.f("ix_prescriptions_source_transcript_id"), "prescriptions", ["source_transcript_id"], unique=False)
    op.create_index(op.f("ix_prescriptions_source_soap_note_id"), "prescriptions", ["source_soap_note_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_prescriptions_source_soap_note_id"), table_name="prescriptions")
    op.drop_index(op.f("ix_prescriptions_source_transcript_id"), table_name="prescriptions")
    op.drop_index(op.f("ix_prescriptions_rejected_by_user_id"), table_name="prescriptions")
    op.drop_index(op.f("ix_prescriptions_approved_by_user_id"), table_name="prescriptions")
    op.drop_constraint("fk_prescriptions_source_soap_note_id_clinical_notes", "prescriptions", type_="foreignkey")
    op.drop_constraint("fk_prescriptions_source_transcript_id_transcripts", "prescriptions", type_="foreignkey")
    op.drop_constraint("fk_prescriptions_rejected_by_user_id_users", "prescriptions", type_="foreignkey")
    op.drop_constraint("fk_prescriptions_approved_by_user_id_users", "prescriptions", type_="foreignkey")
    op.alter_column("prescription_items", "frequency", existing_type=sa.String(length=100), nullable=False)
    op.alter_column("prescription_items", "dosage", existing_type=sa.String(length=100), nullable=False)
    op.alter_column("prescription_items", "medicine_name", existing_type=sa.String(length=200), nullable=False)
    op.drop_column("prescription_items", "confidence")
    op.drop_column("prescription_items", "missing_fields")
    op.drop_column("prescription_items", "source_text")
    op.drop_column("prescriptions", "is_outdated")
    op.drop_column("prescriptions", "generation_error")
    op.drop_column("prescriptions", "generation_status")
    op.drop_column("prescriptions", "model_name")
    op.drop_column("prescriptions", "corrected_data")
    op.drop_column("prescriptions", "original_ai_data")
    op.drop_column("prescriptions", "source_soap_note_id")
    op.drop_column("prescriptions", "source_transcript_id")
    op.drop_column("prescriptions", "rejection_reason")
    op.drop_column("prescriptions", "rejected_by_user_id")
    op.drop_column("prescriptions", "rejected_at")
    op.drop_column("prescriptions", "approved_by_user_id")
