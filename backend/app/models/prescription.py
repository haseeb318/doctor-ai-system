"""Prescription and PrescriptionItem SQLAlchemy models."""

import enum

from sqlalchemy import Boolean, DateTime, Enum, Float, ForeignKey, Integer, JSON, String, Text, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class PrescriptionStatus(str, enum.Enum):
    """Lifecycle status of a prescription."""

    DRAFT = "draft"
    UNDER_REVIEW = "under_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    CANCELLED = "cancelled"


class Prescription(Base):
    """Stores prescription headers requiring doctor review and approval."""

    __tablename__ = "prescriptions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    consultation_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("consultations.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    doctor_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    patient_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("patients.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    status: Mapped[PrescriptionStatus] = mapped_column(
        Enum(
            PrescriptionStatus,
            name="prescription_status",
            values_callable=lambda obj: [e.value for e in obj],
        ),
        nullable=False,
        default=PrescriptionStatus.DRAFT,
        index=True,
    )
    instructions: Mapped[str | None] = mapped_column(Text, nullable=True)
    approved_at: Mapped[DateTime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    approved_by_user_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    rejected_at: Mapped[DateTime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    rejected_by_user_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_transcript_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("transcripts.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )
    source_soap_note_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("clinical_notes.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )
    source_medical_extraction_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("medical_extractions.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )
    source_transcript_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    source_extraction_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    source_soap_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    original_ai_data: Mapped[dict | None] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        nullable=True,
    )
    corrected_data: Mapped[dict | None] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        nullable=True,
    )
    model_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    generation_status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="completed",
        server_default="completed",
    )
    generation_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_outdated: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )
    created_at: Mapped[DateTime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[DateTime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    # Relationships
    consultation = relationship("Consultation", back_populates="prescriptions")
    doctor = relationship("User", back_populates="prescriptions", foreign_keys=[doctor_id])
    patient = relationship("Patient", back_populates="prescriptions")
    approved_by = relationship("User", foreign_keys=[approved_by_user_id], viewonly=True)
    rejected_by = relationship("User", foreign_keys=[rejected_by_user_id], viewonly=True)
    source_transcript = relationship("Transcript")
    source_soap_note = relationship("ClinicalNote")
    source_medical_extraction = relationship("MedicalExtraction")
    items = relationship("PrescriptionItem", back_populates="prescription", passive_deletes=True)


class PrescriptionItem(Base):
    """Stores an individual medication entry within a prescription."""

    __tablename__ = "prescription_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    prescription_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("prescriptions.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    medicine_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    strength: Mapped[str | None] = mapped_column(String(100), nullable=True)
    dosage: Mapped[str | None] = mapped_column(String(100), nullable=True)
    frequency: Mapped[str | None] = mapped_column(String(100), nullable=True)
    duration: Mapped[str | None] = mapped_column(String(100), nullable=True)
    route: Mapped[str | None] = mapped_column(String(100), nullable=True)
    quantity: Mapped[str | None] = mapped_column(String(50), nullable=True)
    additional_instructions: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    missing_fields: Mapped[list] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        nullable=False,
        default=list,
        server_default=text("'[]'"),
    )
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Relationships
    prescription = relationship("Prescription", back_populates="items")
