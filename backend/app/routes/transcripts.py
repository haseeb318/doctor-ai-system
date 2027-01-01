"""Transcript metadata, Gemini transcription results, and correction API routes."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.consultation import Consultation
from app.models.recording import AudioRecording
from app.models.transcript import Transcript
from app.models.user import User, UserRole
from app.schemas.transcript import TranscriptCreate, TranscriptResponse, TranscriptUpdate
from app.services.audit_service import log_activity
from app.services.consultation_service import get_consultation_or_404
from app.services.medical_extraction_service import invalidate_medical_extractions
from app.services.prescription_service import invalidate_prescription_drafts
from app.services.soap_note_service import invalidate_soap_notes
from app.utils.dependencies import require_doctor_or_admin

router = APIRouter(prefix="/api/transcripts", tags=["Transcripts"])


@router.post("", response_model=TranscriptResponse, status_code=status.HTTP_201_CREATED)
def create_transcript(
    payload: TranscriptCreate,
    current_user: User = Depends(require_doctor_or_admin),
    db: Session = Depends(get_db),
):
    """Store a transcript version for an authorized consultation."""
    consultation = get_consultation_or_404(db, payload.consultation_id, current_user)
    if payload.recording_id is not None:
        recording = (
            db.query(AudioRecording)
            .filter(
                AudioRecording.id == payload.recording_id,
                AudioRecording.consultation_id == consultation.id,
            )
            .first()
        )
        if not recording:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Linked audio recording not found for this consultation",
            )

    transcript = Transcript(**payload.model_dump())
    db.add(transcript)
    db.flush()
    invalidate_medical_extractions(db, consultation.id)
    invalidate_soap_notes(db, consultation.id)
    invalidate_prescription_drafts(db, consultation.id)
    db.commit()
    db.refresh(transcript)

    log_activity(
        db,
        user_id=current_user.id,
        action="TRANSCRIPT_CREATED",
        entity_type="transcript",
        entity_id=transcript.id,
        details=f"Stored transcript metadata for consultation {consultation.id}",
    )
    return transcript


@router.get("", response_model=list[TranscriptResponse])
def list_transcripts(
    consultation_id: int | None = Query(default=None, gt=0),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_doctor_or_admin),
    db: Session = Depends(get_db),
):
    """List transcripts scoped to the authenticated doctor's consultations."""
    query = db.query(Transcript).join(Consultation, Transcript.consultation_id == Consultation.id)
    if current_user.role != UserRole.ADMIN:
        query = query.filter(Consultation.doctor_id == current_user.id)
    if consultation_id is not None:
        query = query.filter(Transcript.consultation_id == consultation_id)
    return (
        query.order_by(Transcript.updated_at.desc(), Transcript.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )


@router.get("/{transcript_id}", response_model=TranscriptResponse)
def get_transcript(
    transcript_id: int,
    current_user: User = Depends(require_doctor_or_admin),
    db: Session = Depends(get_db),
):
    """Retrieve a transcript record (ownership enforced)."""
    transcript = db.query(Transcript).filter(Transcript.id == transcript_id).first()
    if not transcript:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transcript not found",
        )
    get_consultation_or_404(db, transcript.consultation_id, current_user)
    return transcript


@router.put("/{transcript_id}", response_model=TranscriptResponse)
def update_transcript(
    transcript_id: int,
    payload: TranscriptUpdate,
    current_user: User = Depends(require_doctor_or_admin),
    db: Session = Depends(get_db),
):
    """Save corrected transcript text while preserving the generated original."""
    transcript = db.query(Transcript).filter(Transcript.id == transcript_id).first()
    if transcript is None:
        raise HTTPException(status_code=404, detail="Transcript not found")
    get_consultation_or_404(db, transcript.consultation_id, current_user)
    if transcript.transcription_status != "completed":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only completed transcripts can be edited",
        )

    updates = payload.model_dump(exclude_unset=True)
    if not updates:
        raise HTTPException(status_code=422, detail="No transcript correction was provided")
    if "corrected_text" in updates:
        value = updates["corrected_text"]
        if value is not None and not value.strip():
            raise HTTPException(status_code=422, detail="Corrected transcript cannot be blank")
        transcript.corrected_text = value.strip() if value is not None else None

    invalidate_medical_extractions(db, transcript.consultation_id)
    invalidate_soap_notes(db, transcript.consultation_id)
    invalidate_prescription_drafts(db, transcript.consultation_id)
    db.commit()
    db.refresh(transcript)
    log_activity(
        db,
        user_id=current_user.id,
        action="TRANSCRIPT_CORRECTED",
        entity_type="transcript",
        entity_id=transcript.id,
        details=f"Saved transcript correction for consultation {transcript.consultation_id}",
    )
    return transcript
