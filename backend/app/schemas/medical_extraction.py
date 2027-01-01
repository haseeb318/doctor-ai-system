"""Validated request and response schemas for medical information extraction."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

EvidenceSource = Literal["Patient-reported", "Doctor-reported", "Transcript", "Unclear"]
SymptomStatus = Literal[
    "Present", "Absent", "Unclear", "Resolved", "Historical", "Discussed"
]
MedicationStatus = Literal["Current", "Discussed", "Unclear"]
ExtractionStatus = Literal["pending", "processing", "completed", "failed"]


class ExtractionSchema(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ChiefComplaint(ExtractionSchema):
    value: str | None = None
    source: EvidenceSource | None = None
    context: str | None = None


class Symptom(ExtractionSchema):
    name: str = Field(min_length=1, max_length=300)
    duration: str | None = None
    severity: str | None = None
    frequency: str | None = None
    status: SymptomStatus = "Unclear"
    source: EvidenceSource = "Unclear"
    context: str | None = None


class MedicalFact(ExtractionSchema):
    value: str = Field(min_length=1, max_length=2000)
    source: EvidenceSource = "Unclear"
    context: str | None = None


class MedicationMention(ExtractionSchema):
    name: str = Field(min_length=1, max_length=300)
    status: MedicationStatus = "Unclear"
    dosage: str | None = None
    duration: str | None = None
    source: EvidenceSource = "Unclear"
    context: str | None = None


class VitalSign(ExtractionSchema):
    name: str = Field(min_length=1, max_length=100)
    value: str | None = None
    unit: str | None = None
    source: EvidenceSource = "Unclear"
    context: str | None = None


class UncertainInformation(ExtractionSchema):
    value: str = Field(min_length=1, max_length=2000)
    source: EvidenceSource = "Unclear"
    context: str | None = None


class MedicalExtractionData(ExtractionSchema):
    chief_complaint: ChiefComplaint = Field(default_factory=ChiefComplaint)
    symptoms: list[Symptom] = Field(default_factory=list)
    medical_history: list[MedicalFact] = Field(default_factory=list)
    current_medications: list[MedicationMention] = Field(default_factory=list)
    allergies: list[MedicalFact] = Field(default_factory=list)
    family_history: list[MedicalFact] = Field(default_factory=list)
    social_history: list[MedicalFact] = Field(default_factory=list)
    examination_findings: list[MedicalFact] = Field(default_factory=list)
    vital_signs: list[VitalSign] = Field(default_factory=list)
    doctor_observations: list[MedicalFact] = Field(default_factory=list)
    follow_up_instructions: list[MedicalFact] = Field(default_factory=list)
    uncertain_information: list[UncertainInformation] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)


class MedicalExtractionUpdate(ExtractionSchema):
    corrected_data: MedicalExtractionData


class MedicalExtractionResponse(ExtractionSchema):
    model_config = ConfigDict(from_attributes=True, extra="forbid")

    id: int
    consultation_id: int
    transcript_id: int
    source_transcript_text: str
    extracted_data: MedicalExtractionData | None = None
    corrected_data: MedicalExtractionData | None = None
    extraction_status: ExtractionStatus
    model_name: str | None = None
    error_message: str | None = None
    is_outdated: bool
    created_at: datetime
    updated_at: datetime
