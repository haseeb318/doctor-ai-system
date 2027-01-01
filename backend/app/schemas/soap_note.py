"""Pydantic schemas for structured, reviewable SOAP notes."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

SoapSource = Literal["Patient-reported", "Doctor-reported", "Transcript", "Unclear"]


class SoapSchema(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class SoapStatement(SoapSchema):
    text: str = Field(min_length=1, max_length=4000)
    source: SoapSource = "Unclear"
    context: str | None = None


class SubjectiveSection(SoapSchema):
    chief_complaint: str = "Not documented"
    history_of_present_illness: str = "Not documented"
    symptoms: list[SoapStatement] = Field(default_factory=list)
    medical_history: list[SoapStatement] = Field(default_factory=list)
    current_medications: list[SoapStatement] = Field(default_factory=list)
    allergies: list[SoapStatement] = Field(default_factory=list)
    family_history: list[SoapStatement] = Field(default_factory=list)
    social_history: list[SoapStatement] = Field(default_factory=list)


class ObjectiveSection(SoapSchema):
    vital_signs: list[SoapStatement] = Field(default_factory=list)
    physical_examination: list[SoapStatement] = Field(default_factory=list)
    other_findings: list[SoapStatement] = Field(default_factory=list)


class AssessmentSection(SoapSchema):
    documented_diagnoses: list[SoapStatement] = Field(default_factory=list)
    clinical_impression: str = "No diagnosis documented."
    uncertainties: list[SoapStatement] = Field(default_factory=list)


class PlanSection(SoapSchema):
    treatment_plan: list[SoapStatement] = Field(default_factory=list)
    investigations: list[SoapStatement] = Field(default_factory=list)
    follow_up: list[SoapStatement] = Field(default_factory=list)
    patient_counseling: list[SoapStatement] = Field(default_factory=list)


class SoapNoteContent(SoapSchema):
    subjective: SubjectiveSection = Field(default_factory=SubjectiveSection)
    objective: ObjectiveSection = Field(default_factory=ObjectiveSection)
    assessment: AssessmentSection = Field(default_factory=AssessmentSection)
    plan: PlanSection = Field(default_factory=PlanSection)
    missing_information: list[str] = Field(default_factory=list)
    review_required: Literal[True] = True


SoapGenerationStatus = Literal["pending", "processing", "completed", "failed"]
SoapReviewStatus = Literal["draft", "under_review", "approved", "rejected"]
