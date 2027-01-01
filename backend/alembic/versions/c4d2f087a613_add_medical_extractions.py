"""Add versioned structured medical extractions.

Revision ID: c4d2f087a613
Revises: 96f83a1c420d
Create Date: 2027-01-01
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "c4d2f087a613"
down_revision: Union[str, Sequence[str], None] = "96f83a1c420d"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "medical_extractions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("consultation_id", sa.Integer(), nullable=False),
        sa.Column("transcript_id", sa.Integer(), nullable=False),
        sa.Column("source_transcript_text", sa.Text(), nullable=False),
        sa.Column("source_transcript_hash", sa.String(length=64), nullable=False),
        sa.Column("extracted_data", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("corrected_data", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("extraction_status", sa.String(length=20), nullable=False),
        sa.Column("model_name", sa.String(length=100), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("is_outdated", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["consultation_id"], ["consultations.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["transcript_id"], ["transcripts.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_medical_extractions_consultation_id"),
        "medical_extractions",
        ["consultation_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_medical_extractions_transcript_id"),
        "medical_extractions",
        ["transcript_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_medical_extractions_id"),
        "medical_extractions",
        ["id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_medical_extractions_id"), table_name="medical_extractions")
    op.drop_index(
        op.f("ix_medical_extractions_transcript_id"),
        table_name="medical_extractions",
    )
    op.drop_index(
        op.f("ix_medical_extractions_consultation_id"),
        table_name="medical_extractions",
    )
    op.drop_table("medical_extractions")
