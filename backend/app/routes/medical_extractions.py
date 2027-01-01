"""Authorized medical information extraction APIs."""

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.audit_log import AuditLog
from app.models.consultation import Consultation
from app.models.medical_extraction import MedicalExtraction
from app.models.transcript import Transcript
from app.models.user import User
from app.schemas.medical_extraction import (
    MedicalExtractionResponse,
    MedicalExtractionUpdate,
)
from app.services.consultation_service import (
    ensure_consultation_access,
    get_consultation_or_404,
)
from app.services.medical_extraction_service import (
    invalidate_medical_extractions,
    process_medical_extraction,
    transcript_content_hash,
)
from app.services.prescription_service import invalidate_prescription_drafts
from app.services.soap_note_service import invalidate_soap_notes
from app.utils.dependencies import require_doctor_or_admin

consultation_router = APIRouter(prefix="/api/consultations", tags=["Medical Extraction"])
extraction_router = APIRouter(prefix="/api/medical-extractions", tags=["Medical Extraction"])


def _latest_completed_transcript(db: Session, consultation_id: int) -> Transcript | None:
    return (
        db.query(Transcript)
        .filter(
            Transcript.consultation_id == consultation_id,
            Transcript.transcription_status == "completed",
        )
        .order_by(Transcript.updated_at.desc(), Transcript.id.desc())
        .first()
    )


def _effective_transcript_text(transcript: Transcript) -> str:
    if transcript.corrected_text is not None:
        return transcript.corrected_text
    return transcript.transcript_text


def _is_extraction_outdated(db: Session, extraction: MedicalExtraction) -> bool:
    transcript = _latest_completed_transcript(db, extraction.consultation_id)
    if transcript is None:
        return True
    return (
        extraction.is_outdated
        or transcript.id != extraction.transcript_id
        or transcript_content_hash(_effective_transcript_text(transcript))
        != extraction.source_transcript_hash
    )


@consultation_router.post(
    "/{consultation_id}/extract-medical-info",
    response_model=MedicalExtractionResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def create_medical_extraction(
    consultation_id: int,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(require_doctor_or_admin),
    db: Session = Depends(get_db),
):
    """Queue Gemini extraction from the latest completed saved transcript."""
    consultation = (
        db.query(Consultation)
        .filter(Consultation.id == consultation_id)
        .with_for_update()
        .first()
    )
    if consultation is None:
        raise HTTPException(status_code=404, detail="Consultation not found")
    ensure_consultation_access(consultation, current_user)

    transcript = _latest_completed_transcript(db, consultation.id)
    if transcript is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A completed saved transcript is required before extraction.",
        )
    source_text = _effective_transcript_text(transcript)
    if not source_text.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="The saved transcript is empty and cannot be extracted.",
        )
    source_hash = transcript_content_hash(source_text)

    previous = (
        db.query(MedicalExtraction)
        .filter(MedicalExtraction.consultation_id == consultation.id)
        .order_by(MedicalExtraction.created_at.desc(), MedicalExtraction.id.desc())
        .first()
    )
    if (
        previous is not None
        and previous.transcript_id == transcript.id
        and previous.source_transcript_hash == source_hash
        and not previous.is_outdated
        and previous.extraction_status != "failed"
    ):
        return previous

    invalidate_medical_extractions(db, consultation.id)
    invalidate_soap_notes(db, consultation.id)
    extraction = MedicalExtraction(
        consultation_id=consultation.id,
        transcript_id=transcript.id,
        source_transcript_text=source_text,
        source_transcript_hash=source_hash,
        extraction_status="pending",
        is_outdated=False,
    )
    db.add(extraction)
    db.flush()
    db.add(
        AuditLog(
            user_id=current_user.id,
            action="MEDICAL_EXTRACTION_QUEUED",
            entity_type="medical_extraction",
            entity_id=extraction.id,
            details=f"Queued extraction for consultation {consultation.id}",
        )
    )
    db.commit()
    db.refresh(extraction)
    background_tasks.add_task(process_medical_extraction, extraction.id)
    return extraction


@consultation_router.get(
    "/{consultation_id}/medical-extraction",
    response_model=MedicalExtractionResponse,
)
def get_medical_extraction(
    consultation_id: int,
    current_user: User = Depends(require_doctor_or_admin),
    db: Session = Depends(get_db),
):
    """Return the latest extraction and flag stale transcript snapshots."""
    consultation = get_consultation_or_404(db, consultation_id, current_user)
    extraction = (
        db.query(MedicalExtraction)
        .filter(MedicalExtraction.consultation_id == consultation.id)
        .order_by(MedicalExtraction.created_at.desc(), MedicalExtraction.id.desc())
        .first()
    )
    if extraction is None:
        raise HTTPException(status_code=404, detail="No medical extraction found")

    outdated = _is_extraction_outdated(db, extraction)
    if outdated and not extraction.is_outdated:
        extraction.is_outdated = True
        db.commit()
        db.refresh(extraction)
    return extraction


@extraction_router.put(
    "/{extraction_id}",
    response_model=MedicalExtractionResponse,
)
def update_medical_extraction(
    extraction_id: int,
    payload: MedicalExtractionUpdate,
    current_user: User = Depends(require_doctor_or_admin),
    db: Session = Depends(get_db),
):
    """Save doctor corrections without replacing the original AI extraction."""
    extraction = (
        db.query(MedicalExtraction)
        .filter(MedicalExtraction.id == extraction_id)
        .first()
    )
    if extraction is None:
        raise HTTPException(status_code=404, detail="Medical extraction not found")
    get_consultation_or_404(db, extraction.consultation_id, current_user)
    if extraction.extraction_status != "completed":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only completed medical extractions can be corrected.",
        )
    if _is_extraction_outdated(db, extraction):
        extraction.is_outdated = True
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This extraction is outdated. Regenerate it from the latest transcript first.",
        )

    extraction.corrected_data = payload.corrected_data.model_dump(mode="json")
    invalidate_soap_notes(db, extraction.consultation_id)
    invalidate_prescription_drafts(db, extraction.consultation_id)
    db.add(
        AuditLog(
            user_id=current_user.id,
            action="MEDICAL_EXTRACTION_CORRECTED",
            entity_type="medical_extraction",
            entity_id=extraction.id,
            details=f"Saved doctor corrections for consultation {extraction.consultation_id}",
        )
    )
    db.commit()
    db.refresh(extraction)
    return extraction
