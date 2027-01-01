"""Scope patients to doctors and track prescription source freshness.

Revision ID: d14e9f607a8b
Revises: b7c1d2e3f456
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "d14e9f607a8b"
down_revision: Union[str, Sequence[str], None] = "b7c1d2e3f456"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("patients", sa.Column("owner_user_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        "fk_patients_owner_user_id_users",
        "patients",
        "users",
        ["owner_user_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(op.f("ix_patients_owner_user_id"), "patients", ["owner_user_id"], unique=False)
    op.execute(
        """
        UPDATE patients AS p
        SET owner_user_id = consultation_owners.doctor_id
        FROM (
            SELECT patient_id, MIN(doctor_id) AS doctor_id
            FROM consultations
            JOIN users ON users.id = consultations.doctor_id
            WHERE users.role = 'doctor'
            GROUP BY patient_id
            HAVING COUNT(DISTINCT doctor_id) = 1
        ) AS consultation_owners
        WHERE p.id = consultation_owners.patient_id
        """
    )

    op.add_column(
        "prescriptions",
        sa.Column("source_medical_extraction_id", sa.Integer(), nullable=True),
    )
    op.add_column("prescriptions", sa.Column("source_transcript_hash", sa.String(length=64), nullable=True))
    op.add_column("prescriptions", sa.Column("source_extraction_hash", sa.String(length=64), nullable=True))
    op.add_column("prescriptions", sa.Column("source_soap_hash", sa.String(length=64), nullable=True))
    op.create_foreign_key(
        "fk_prescriptions_source_extraction_id_medical_extractions",
        "prescriptions",
        "medical_extractions",
        ["source_medical_extraction_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_index(
        op.f("ix_prescriptions_source_medical_extraction_id"),
        "prescriptions",
        ["source_medical_extraction_id"],
        unique=False,
    )

    op.execute(
        "UPDATE prescription_items SET missing_fields = '[]'::jsonb WHERE missing_fields IS NULL"
    )
    op.alter_column(
        "prescription_items",
        "missing_fields",
        existing_type=postgresql.JSONB(astext_type=sa.Text()),
        server_default=sa.text("'[]'::jsonb"),
        nullable=False,
    )


def downgrade() -> None:
    op.alter_column(
        "prescription_items",
        "missing_fields",
        existing_type=postgresql.JSONB(astext_type=sa.Text()),
        server_default=None,
        nullable=True,
    )
    op.drop_index(
        op.f("ix_prescriptions_source_medical_extraction_id"),
        table_name="prescriptions",
    )
    op.drop_constraint(
        "fk_prescriptions_source_extraction_id_medical_extractions",
        "prescriptions",
        type_="foreignkey",
    )
    op.drop_column("prescriptions", "source_soap_hash")
    op.drop_column("prescriptions", "source_extraction_hash")
    op.drop_column("prescriptions", "source_transcript_hash")
    op.drop_column("prescriptions", "source_medical_extraction_id")
    op.drop_index(op.f("ix_patients_owner_user_id"), table_name="patients")
    op.drop_constraint("fk_patients_owner_user_id_users", "patients", type_="foreignkey")
    op.drop_column("patients", "owner_user_id")
