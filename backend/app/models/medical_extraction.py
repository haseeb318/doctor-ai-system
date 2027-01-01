"""Structured medical information extracted from a saved transcript."""

from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, JSON, String, Text, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class MedicalExtraction(Base):
    """Preserves AI extraction and doctor corrections for a transcript version."""

    __tablename__ = "medical_extractions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    consultation_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("consultations.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    transcript_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("transcripts.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    source_transcript_text: Mapped[str] = mapped_column(Text, nullable=False)
    source_transcript_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    extracted_data: Mapped[dict[str, Any] | None] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        nullable=True,
    )
    corrected_data: Mapped[dict[str, Any] | None] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"),
        nullable=True,
    )
    extraction_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="pending"
    )
    model_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_outdated: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    consultation = relationship("Consultation", back_populates="medical_extractions")
    transcript = relationship("Transcript", back_populates="medical_extractions")
