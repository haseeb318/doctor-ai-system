"""SQLAlchemy database models package.

Importing all models here ensures SQLAlchemy metadata and Alembic
autogenerate can discover every table reliably.
"""

from app.models.audit_log import AuditLog
from app.models.clinical_note import ClinicalNote, ClinicalNoteStatus
from app.models.consultation import Consultation, ConsultationStatus
from app.models.medical_extraction import MedicalExtraction
from app.models.patient import Patient
from app.models.prescription import Prescription, PrescriptionItem, PrescriptionStatus
from app.models.recording import AudioRecording
from app.models.transcript import Transcript
from app.models.user import User, UserRole

__all__ = [
    "AuditLog",
    "AudioRecording",
    "ClinicalNote",
    "ClinicalNoteStatus",
    "Consultation",
    "ConsultationStatus",
    "MedicalExtraction",
    "Patient",
    "Prescription",
    "PrescriptionItem",
    "PrescriptionStatus",
    "Transcript",
    "User",
    "UserRole",
]
