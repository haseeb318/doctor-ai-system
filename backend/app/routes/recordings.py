"""Audio recording metadata API routes (no file upload/Whisper yet)."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.consultation import Consultation
from app.models.recording import AudioRecording
from app.models.user import User, UserRole
from app.schemas.recording import AudioRecordingCreate, AudioRecordingResponse
from app.services.audit_service import log_activity
from app.services.consultation_service import get_consultation_or_404
from app.utils.dependencies import require_doctor_or_admin

router = APIRouter(prefix="/api/recordings", tags=["Recordings"])


@router.post("", response_model=AudioRecordingResponse, status_code=status.HTTP_201_CREATED)
def create_recording_metadata(
    payload: AudioRecordingCreate,
    current_user: User = Depends(require_doctor_or_admin),
    db: Session = Depends(get_db),
):
    """Store audio recording metadata for an authorized consultation."""
    consultation = get_consultation_or_404(db, payload.consultation_id, current_user)
    recording = AudioRecording(**payload.model_dump())
    db.add(recording)
    db.commit()
    db.refresh(recording)

    log_activity(
        db,
        user_id=current_user.id,
        action="RECORDING_METADATA_CREATED",
        entity_type="audio_recording",
        entity_id=recording.id,
        details=f"Recorded audio metadata for consultation {consultation.id}",
    )
    return recording


@router.get("", response_model=list[AudioRecordingResponse])
def list_recordings(
    consultation_id: int | None = Query(default=None, gt=0),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_doctor_or_admin),
    db: Session = Depends(get_db),
):
    """List recording metadata scoped to the authenticated doctor's consultations."""
    query = db.query(AudioRecording).join(Consultation, AudioRecording.consultation_id == Consultation.id)
    if current_user.role != UserRole.ADMIN:
        query = query.filter(Consultation.doctor_id == current_user.id)
    if consultation_id is not None:
        query = query.filter(AudioRecording.consultation_id == consultation_id)
    return (
        query.order_by(AudioRecording.created_at.desc(), AudioRecording.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )


@router.get("/{recording_id}", response_model=AudioRecordingResponse)
def get_recording(
    recording_id: int,
    current_user: User = Depends(require_doctor_or_admin),
    db: Session = Depends(get_db),
):
    """Retrieve audio recording metadata (ownership enforced)."""
    recording = db.query(AudioRecording).filter(AudioRecording.id == recording_id).first()
    if not recording:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Audio recording not found",
        )
    # Enforce ownership via parent consultation
    get_consultation_or_404(db, recording.consultation_id, current_user)
    return recording
