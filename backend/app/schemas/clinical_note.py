"""Pydantic v2 schemas for ClinicalNote entity."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models.clinical_note import ClinicalNoteStatus
from app.schemas.soap_note import (
    SoapGenerationStatus,
    SoapNoteContent,
    SoapReviewStatus,
)


class ClinicalNoteBase(BaseModel):
    """Shared clinical note (SOAP) fields."""

    consultation_id: int = Field(..., gt=0)
    doctor_id: int = Field(..., gt=0)
    subjective: str = ""
    objective: str = ""
    assessment: str = ""
    plan: str = ""
    status: ClinicalNoteStatus = ClinicalNoteStatus.DRAFT


class ClinicalNoteCreate(ClinicalNoteBase):
    """Schema for creating a clinical note draft."""


class ClinicalNoteUpdate(BaseModel):
    """Schema for updating a clinical note."""

    subjective: str | None = None
    objective: str | None = None
    assessment: str | None = None
    plan: str | None = None
    status: ClinicalNoteStatus | None = None
    approved_at: datetime | None = None
    soap_content: SoapNoteContent | None = None
    review_status: Literal["draft", "under_review"] | None = None


class ClinicalNoteResponse(ClinicalNoteBase):
    """Clinical note response schema."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    approved_at: datetime | None
    created_at: datetime
    updated_at: datetime
    transcript_id: int | None = None
    medical_extraction_id: int | None = None
    generated_soap: SoapNoteContent | None = None
    corrected_soap: SoapNoteContent | None = None
    generation_status: SoapGenerationStatus = "completed"
    review_status: SoapReviewStatus = "draft"
    model_name: str | None = None
    generation_error: str | None = None
    is_outdated: bool = False
    approved_by_user_id: int | None = None
