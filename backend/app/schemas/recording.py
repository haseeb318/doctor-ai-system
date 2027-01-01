"""Pydantic v2 schemas for AudioRecording entity."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class AudioRecordingBase(BaseModel):
    """Shared audio recording metadata fields."""

    consultation_id: int = Field(..., gt=0)
    file_name: str = Field(..., min_length=1, max_length=255)
    duration_seconds: float | None = Field(default=None, ge=0)
    file_size: int = Field(..., ge=0)
    recording_status: str = Field(default="uploaded", min_length=1, max_length=50)
    mime_type: str | None = Field(default=None, max_length=100)


class AudioRecordingResponse(AudioRecordingBase):
    """Safe audio recording metadata (never exposes its storage key)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
