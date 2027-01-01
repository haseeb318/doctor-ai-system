"""Generate and retrieve versioned SOAP note drafts."""

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.audit_log import AuditLog
from app.models.clinical_note import ClinicalNote, ClinicalNoteStatus
from app.models.consultation import Consultation
from app.models.user import User
from app.schemas.clinical_note import ClinicalNoteResponse
from app.services.consultation_service import ensure_consultation_access, get_consultation_or_404
from app.services.soap_note_service import (
    SoapNoteSourceError,
    get_current_soap_sources,
    invalidate_soap_notes,
    process_soap_generation,
    soap_note_is_outdated,
)
from app.utils.dependencies import require_doctor_or_admin

router = APIRouter(tags=["SOAP Notes"])


def _latest_generated_note(db: Session, consultation_id: int) -> ClinicalNote | None:
    return (
        db.query(ClinicalNote)
        .filter(
            ClinicalNote.consultation_id == consultation_id,
            ClinicalNote.transcript_id.is_not(None),
        )
        .order_by(ClinicalNote.created_at.desc(), ClinicalNote.id.desc())
        .first()
    )


def _queue_note(
    db: Session,
    background_tasks: BackgroundTasks,
    consultation: Consultation,
    current_user: User,
    sources,
    *,
    action: str,
) -> ClinicalNote:
    invalidate_soap_notes(db, consultation.id, current_sources=sources)
    note = ClinicalNote(
        consultation_id=consultation.id,
        doctor_id=consultation.doctor_id,
        subjective="",
        objective="",
        assessment="",
        plan="",
        transcript_id=sources.transcript.id,
        medical_extraction_id=sources.extraction.id,
        source_transcript_text=sources.transcript_text,
        source_extraction_data=sources.extraction_data.model_dump(mode="json"),
        source_transcript_hash=sources.transcript_hash,
        source_extraction_hash=sources.extraction_hash,
        generation_status="pending",
        review_status="draft",
        is_outdated=False,
        status=ClinicalNoteStatus.DRAFT,
        approved_at=None,
        approved_by_user_id=None,
    )
    db.add(note)
    db.flush()
    db.add(
        AuditLog(
            user_id=current_user.id,
            action=action,
            entity_type="clinical_note",
            entity_id=note.id,
            details=f"Queued SOAP generation for consultation {consultation.id}",
        )
    )
    db.commit()
    db.refresh(note)
    background_tasks.add_task(process_soap_generation, note.id)
    return note


@router.post(
    "/api/consultations/{consultation_id}/generate-soap",
    response_model=ClinicalNoteResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def generate_consultation_soap(
    consultation_id: int,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(require_doctor_or_admin),
    db: Session = Depends(get_db),
):
    """Queue a SOAP draft from the current transcript and medical extraction."""
    consultation = (
        db.query(Consultation)
        .filter(Consultation.id == consultation_id)
        .with_for_update()
        .first()
    )
    if consultation is None:
        raise HTTPException(status_code=404, detail="Consultation not found")
    ensure_consultation_access(consultation, current_user)
    try:
        sources = get_current_soap_sources(db, consultation.id)
    except SoapNoteSourceError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error

    previous = _latest_generated_note(db, consultation.id)
    if (
        previous is not None
        and previous.generation_status in {"pending", "processing", "completed"}
        and not soap_note_is_outdated(db, previous)
        and previous.transcript_id == sources.transcript.id
        and previous.medical_extraction_id == sources.extraction.id
        and previous.source_transcript_hash == sources.transcript_hash
        and previous.source_extraction_hash == sources.extraction_hash
    ):
        return previous

    return _queue_note(
        db,
        background_tasks,
        consultation,
        current_user,
        sources,
        action="SOAP_NOTE_GENERATION_QUEUED",
    )


@router.get(
    "/api/consultations/{consultation_id}/soap-note",
    response_model=ClinicalNoteResponse,
)
def get_consultation_soap(
    consultation_id: int,
    current_user: User = Depends(require_doctor_or_admin),
    db: Session = Depends(get_db),
):
    """Return the latest generated SOAP note and persist its outdated state."""
    consultation = get_consultation_or_404(db, consultation_id, current_user)
    note = _latest_generated_note(db, consultation.id)
    if note is None:
        raise HTTPException(status_code=404, detail="No generated SOAP note found")
    if soap_note_is_outdated(db, note) and not note.is_outdated:
        note.is_outdated = True
        db.commit()
        db.refresh(note)
    return note


@router.post(
    "/api/soap-notes/{note_id}/regenerate",
    response_model=ClinicalNoteResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def regenerate_soap_note(
    note_id: int,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(require_doctor_or_admin),
    db: Session = Depends(get_db),
):
    """Create a new SOAP version without overwriting prior or approved notes."""
    previous = db.query(ClinicalNote).filter(ClinicalNote.id == note_id).first()
    if previous is None or previous.transcript_id is None:
        raise HTTPException(status_code=404, detail="Generated SOAP note not found")
    consultation = get_consultation_or_404(db, previous.consultation_id, current_user)
    try:
        sources = get_current_soap_sources(db, consultation.id)
    except SoapNoteSourceError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    if previous.generation_status in {"pending", "processing"} and (
        previous.transcript_id == sources.transcript.id
        and previous.medical_extraction_id == sources.extraction.id
        and previous.source_transcript_hash == sources.transcript_hash
        and previous.source_extraction_hash == sources.extraction_hash
    ):
        raise HTTPException(
            status_code=409,
            detail="SOAP generation is already in progress for the current source version.",
        )
    return _queue_note(
        db,
        background_tasks,
        consultation,
        current_user,
        sources,
        action="SOAP_NOTE_REGENERATION_QUEUED",
    )
