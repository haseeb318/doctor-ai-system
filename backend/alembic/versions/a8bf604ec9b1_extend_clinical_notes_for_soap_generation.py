"""Extend clinical notes for versioned Gemini SOAP drafts.

Revision ID: a8bf604ec9b1
Revises: c4d2f087a613
Create Date: 2027-01-01
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "a8bf604ec9b1"
down_revision: Union[str, Sequence[str], None] = "c4d2f087a613"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "clinical_notes",
        sa.Column("transcript_id", sa.Integer(), nullable=True),
    )
    op.add_column(
        "clinical_notes",
        sa.Column("medical_extraction_id", sa.Integer(), nullable=True),
    )
    op.add_column(
        "clinical_notes",
        sa.Column("generated_soap", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.add_column(
        "clinical_notes",
        sa.Column("corrected_soap", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.add_column(
        "clinical_notes",
        sa.Column("source_transcript_text", sa.Text(), nullable=True),
    )
    op.add_column(
        "clinical_notes",
        sa.Column(
            "source_extraction_data",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
        ),
    )
    op.add_column(
        "clinical_notes",
        sa.Column(
            "generation_status",
            sa.String(length=20),
            server_default="completed",
            nullable=False,
        ),
    )
    op.add_column(
        "clinical_notes",
        sa.Column(
            "review_status",
            sa.String(length=20),
            server_default="draft",
            nullable=False,
        ),
    )
    op.add_column(
        "clinical_notes",
        sa.Column("model_name", sa.String(length=100), nullable=True),
    )
    op.add_column(
        "clinical_notes",
        sa.Column("generation_error", sa.Text(), nullable=True),
    )
    op.add_column(
        "clinical_notes",
        sa.Column("source_transcript_hash", sa.String(length=64), nullable=True),
    )
    op.add_column(
        "clinical_notes",
        sa.Column("source_extraction_hash", sa.String(length=64), nullable=True),
    )
    op.add_column(
        "clinical_notes",
        sa.Column(
            "is_outdated",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
    )
    op.add_column(
        "clinical_notes",
        sa.Column("approved_by_user_id", sa.Integer(), nullable=True),
    )
    op.execute(
        "UPDATE clinical_notes SET review_status = 'approved' "
        "WHERE status::text = 'approved'"
    )
    op.create_foreign_key(
        "fk_clinical_notes_transcript_id_transcripts",
        "clinical_notes",
        "transcripts",
        ["transcript_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "fk_clinical_notes_medical_extraction_id_medical_extractions",
        "clinical_notes",
        "medical_extractions",
        ["medical_extraction_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "fk_clinical_notes_approved_by_user_id_users",
        "clinical_notes",
        "users",
        ["approved_by_user_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(
        op.f("ix_clinical_notes_transcript_id"),
        "clinical_notes",
        ["transcript_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_clinical_notes_medical_extraction_id"),
        "clinical_notes",
        ["medical_extraction_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_clinical_notes_approved_by_user_id"),
        "clinical_notes",
        ["approved_by_user_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_clinical_notes_approved_by_user_id"), table_name="clinical_notes")
    op.drop_index(op.f("ix_clinical_notes_medical_extraction_id"), table_name="clinical_notes")
    op.drop_index(op.f("ix_clinical_notes_transcript_id"), table_name="clinical_notes")
    op.drop_constraint(
        "fk_clinical_notes_approved_by_user_id_users",
        "clinical_notes",
        type_="foreignkey",
    )
    op.drop_constraint(
        "fk_clinical_notes_medical_extraction_id_medical_extractions",
        "clinical_notes",
        type_="foreignkey",
    )
    op.drop_constraint(
        "fk_clinical_notes_transcript_id_transcripts",
        "clinical_notes",
        type_="foreignkey",
    )
    op.drop_column("clinical_notes", "approved_by_user_id")
    op.drop_column("clinical_notes", "is_outdated")
    op.drop_column("clinical_notes", "source_extraction_hash")
    op.drop_column("clinical_notes", "source_transcript_hash")
    op.drop_column("clinical_notes", "generation_error")
    op.drop_column("clinical_notes", "model_name")
    op.drop_column("clinical_notes", "review_status")
    op.drop_column("clinical_notes", "generation_status")
    op.drop_column("clinical_notes", "source_extraction_data")
    op.drop_column("clinical_notes", "source_transcript_text")
    op.drop_column("clinical_notes", "corrected_soap")
    op.drop_column("clinical_notes", "generated_soap")
    op.drop_column("clinical_notes", "medical_extraction_id")
    op.drop_column("clinical_notes", "transcript_id")
