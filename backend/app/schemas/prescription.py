"""Pydantic v2 schemas for Prescription and PrescriptionItem entities."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.prescription import PrescriptionStatus


class PrescriptionItemBase(BaseModel):
    """Shared prescription item fields."""

    medicine_name: str | None = Field(default=None, max_length=200)
    strength: str | None = Field(default=None, max_length=100)
    dosage: str | None = Field(default=None, max_length=100)
    frequency: str | None = Field(default=None, max_length=100)
    duration: str | None = Field(default=None, max_length=100)
    route: str | None = Field(default=None, max_length=100)
    quantity: str | None = Field(default=None, max_length=50)
    additional_instructions: str | None = None
    source_text: str | None = None
    missing_fields: list[str] = Field(default_factory=list)
    confidence: float | None = Field(default=None, ge=0, le=1)


class PrescriptionItemCreate(PrescriptionItemBase):
    """Schema for creating a prescription item."""
    medicine_name: str = Field(..., min_length=1, max_length=200)


class PrescriptionItemUpdate(BaseModel):
    """Schema for updating a prescription item."""

    medicine_name: str | None = Field(default=None, min_length=1, max_length=200)
    strength: str | None = Field(default=None, max_length=100)
    dosage: str | None = Field(default=None, min_length=1, max_length=100)
    frequency: str | None = Field(default=None, min_length=1, max_length=100)
    duration: str | None = Field(default=None, max_length=100)
    route: str | None = Field(default=None, max_length=100)
    quantity: str | None = Field(default=None, max_length=50)
    additional_instructions: str | None = None
    source_text: str | None = None
    missing_fields: list[str] | None = None
    confidence: float | None = Field(default=None, ge=0, le=1)


class PrescriptionItemResponse(PrescriptionItemBase):
    """Prescription item response schema."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    prescription_id: int

    @field_validator("missing_fields", mode="before")
    @classmethod
    def default_missing_fields_for_legacy_items(cls, value):
        return [] if value is None else value


class PrescriptionBase(BaseModel):
    """Shared prescription fields."""

    consultation_id: int = Field(..., gt=0)
    doctor_id: int = Field(..., gt=0)
    patient_id: int = Field(..., gt=0)
    status: PrescriptionStatus = PrescriptionStatus.DRAFT
    instructions: str | None = None


class PrescriptionCreate(PrescriptionBase):
    """Schema for creating a prescription draft with optional items."""

    items: list[PrescriptionItemCreate] = Field(default_factory=list)


class PrescriptionUpdate(BaseModel):
    """Schema for updating a prescription header."""

    status: PrescriptionStatus | None = None
    instructions: str | None = None
    approved_at: datetime | None = None


class PrescriptionGenerationMedication(BaseModel):
    model_config = ConfigDict(extra="forbid")

    medication_name: str | None = Field(default=None, max_length=200)
    strength: str | None = Field(default=None, max_length=100)
    dosage: str | None = Field(default=None, max_length=100)
    route: str | None = Field(default=None, max_length=100)
    frequency: str | None = Field(default=None, max_length=100)
    duration: str | None = Field(default=None, max_length=100)
    quantity: str | None = Field(default=None, max_length=50)
    instructions: str | None = None
    source_text: str | None = None
    missing_fields: list[str] = Field(default_factory=list)
    confidence: float | None = Field(default=None, ge=0, le=1)


class PrescriptionGenerationContent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    patient_id: int | None = None
    consultation_id: int | None = None
    medications: list[PrescriptionGenerationMedication] = Field(default_factory=list)
    additional_instructions: list[str] = Field(default_factory=list)
    follow_up: list[str] = Field(default_factory=list)
    requires_doctor_review: Literal[True] = True


class PrescriptionResponse(PrescriptionBase):
    """Prescription response schema including line items."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    approved_at: datetime | None
    approved_by_user_id: int | None = None
    rejected_at: datetime | None = None
    rejected_by_user_id: int | None = None
    rejection_reason: str | None = None
    source_transcript_id: int | None = None
    source_soap_note_id: int | None = None
    source_medical_extraction_id: int | None = None
    original_ai_data: PrescriptionGenerationContent | None = None
    corrected_data: dict | None = None
    model_name: str | None = None
    generation_status: Literal["pending", "processing", "completed", "failed"] = "completed"
    generation_error: str | None = None
    is_outdated: bool = False
    created_at: datetime
    updated_at: datetime
    items: list[PrescriptionItemResponse] = Field(default_factory=list)
