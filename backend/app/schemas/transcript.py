"""Pydantic v2 schemas for Transcript entity."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

TranscriptionStatus = Literal["pending", "processing", "completed", "failed"]


class TranscriptBase(BaseModel):
    """Shared transcript fields."""

    consultation_id: int = Field(..., gt=0)
    recording_id: int | None = Field(default=None, gt=0)
    transcript_text: str = Field(..., min_length=0)
    language: str | None = Field(default=None, max_length=20)
    transcription_status: TranscriptionStatus = "completed"


class TranscriptCreate(TranscriptBase):
    """Schema for creating a transcript version."""

    transcript_text: str = Field(..., min_length=1)


class TranscriptUpdate(BaseModel):
    """Schema for saving a doctor's correction without changing the original."""

    corrected_text: str | None = Field(default=None, min_length=1)


class TranscriptResponse(TranscriptBase):
    """Transcript response schema."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime
    corrected_text: str | None = None
    error_message: str | None = None
