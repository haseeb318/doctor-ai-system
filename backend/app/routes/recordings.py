"""Private audio recording upload and access API."""

import logging
import os
import re
import uuid
from pathlib import Path

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.audit_log import AuditLog
from app.models.consultation import Consultation
from app.models.recording import AudioRecording
from app.models.transcript import Transcript
from app.models.user import User, UserRole
from app.schemas.recording import AudioRecordingResponse
from app.schemas.transcript import TranscriptResponse
from app.services.audit_service import log_activity
from app.services.consultation_service import get_consultation_or_404
from app.services.gemini_transcription_service import process_transcription_job
from app.services.recording_storage_service import (
    InvalidStoredAudioError,
    detect_audio_type,
    get_recordings_directory,
    resolve_recording_path,
)
from app.utils.dependencies import require_doctor_or_admin

router = APIRouter(prefix="/api/recordings", tags=["Recordings"])

MAX_UPLOAD_BYTES = int(os.getenv("MAX_AUDIO_UPLOAD_BYTES", str(50 * 1024 * 1024)))
if MAX_UPLOAD_BYTES <= 0:
    raise ValueError("MAX_AUDIO_UPLOAD_BYTES must be greater than zero")
DELETE_MODE = os.getenv("RECORDINGS_DELETE_MODE", "archive").strip().lower()
if DELETE_MODE not in {"archive", "delete"}:
    raise ValueError("RECORDINGS_DELETE_MODE must be 'archive' or 'delete'")
CHUNK_SIZE = 1024 * 1024
ALLOWED_EXTENSIONS = {".wav", ".mp3", ".m4a", ".webm"}
logger = logging.getLogger(__name__)


def _safe_display_name(filename: str | None) -> str:
    name = (filename or "recording").replace("\\", "/").split("/")[-1]
    name = re.sub(r"[\x00-\x1f\x7f]", "", name).strip()
    return (name or "recording")[:255]


def _recording_or_404(
    db: Session,
    recording_id: int,
    current_user: User,
    *,
    allow_pending_deletion: bool = False,
) -> AudioRecording:
    recording = (
        db.query(AudioRecording)
        .filter(AudioRecording.id == recording_id)
        .first()
    )
    if recording is None or recording.recording_status == "archived":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Audio recording not found")
    get_consultation_or_404(db, recording.consultation_id, current_user)
    if recording.recording_status == "pending_deletion" and not allow_pending_deletion:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Audio recording not found")
    return recording


def _transcription_recording_or_404(
    db: Session,
    recording_id: int,
    current_user: User,
    *,
    lock: bool = False,
) -> AudioRecording:
    query = db.query(AudioRecording).filter(AudioRecording.id == recording_id)
    if lock:
        query = query.with_for_update()
    recording = query.first()
    if recording is None or recording.recording_status != "uploaded":
        raise HTTPException(status_code=404, detail="Audio recording not found")
    get_consultation_or_404(db, recording.consultation_id, current_user)
    return recording


def _transcript_for_recording(db: Session, recording_id: int, *, lock: bool = False):
    query = (
        db.query(Transcript)
        .filter(Transcript.recording_id == recording_id)
        .order_by(Transcript.id.desc())
    )
    if lock:
        query = query.with_for_update()
    return query.first()


@router.post("/upload", response_model=AudioRecordingResponse, status_code=status.HTTP_201_CREATED)
async def upload_recording(
    consultation_id: int = Form(..., gt=0),
    file: UploadFile = File(...),
    duration_seconds: float | None = Form(default=None, ge=0),
    current_user: User = Depends(require_doctor_or_admin),
    db: Session = Depends(get_db),
):
    """Validate and privately store audio for an authorized consultation."""
    consultation = get_consultation_or_404(db, consultation_id, current_user)
    display_name = _safe_display_name(file.filename)
    extension = Path(display_name).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=415, detail="Unsupported audio file extension")

    storage_dir = get_recordings_directory()
    storage_key = f"{uuid.uuid4().hex}{extension}"
    stored_path = storage_dir / storage_key
    temporary_path: Path | None = None
    try:
        file_descriptor = os.open(stored_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        temporary_path = stored_path
        size = 0
        header = bytearray()
        with os.fdopen(file_descriptor, "wb") as destination:
            while chunk := await file.read(CHUNK_SIZE):
                size += len(chunk)
                if size > MAX_UPLOAD_BYTES:
                    raise HTTPException(
                        status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                        detail="Audio file exceeds the configured upload limit",
                    )
                if len(header) < 16:
                    header.extend(chunk[: 16 - len(header)])
                destination.write(chunk)

        if size == 0:
            raise HTTPException(status_code=400, detail="Audio file is empty")

        detected_type = detect_audio_type(bytes(header))
        if detected_type is None or detected_type[0] != extension:
            raise HTTPException(status_code=415, detail="Audio content does not match a supported format")
        mime_type = detected_type[1]

        recording = AudioRecording(
            consultation_id=consultation.id,
            file_path=storage_key,
            file_name=display_name,
            duration_seconds=duration_seconds,
            file_size=size,
            mime_type=mime_type,
            recording_status="uploaded",
        )
        db.add(recording)
        db.flush()
        db.refresh(recording)
        response = AudioRecordingResponse.model_validate(recording)
        db.add(
            AuditLog(
                user_id=current_user.id,
                action="RECORDING_UPLOADED",
                entity_type="audio_recording",
                entity_id=recording.id,
                details=f"Uploaded audio for consultation {consultation.id}",
            )
        )
        db.commit()
        temporary_path = None
        return response
    except BaseException:
        db.rollback()
        raise
    finally:
        await file.close()
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


@router.get("", response_model=list[AudioRecordingResponse])
def list_recordings(
    consultation_id: int | None = Query(default=None, gt=0),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_doctor_or_admin),
    db: Session = Depends(get_db),
):
    """List non-archived recordings scoped to the authenticated doctor."""
    query = (
        db.query(AudioRecording)
        .join(Consultation, AudioRecording.consultation_id == Consultation.id)
        .filter(AudioRecording.recording_status == "uploaded")
    )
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


@router.post(
    "/{recording_id}/transcribe",
    response_model=TranscriptResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def transcribe_recording(
    recording_id: int,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(require_doctor_or_admin),
    db: Session = Depends(get_db),
):
    """Queue one Gemini transcription job for an authorized recording."""
    recording = _transcription_recording_or_404(
        db, recording_id, current_user, lock=True
    )
    transcript = _transcript_for_recording(db, recording.id, lock=True)
    if transcript is not None:
        if transcript.transcription_status == "failed":
            raise HTTPException(
                status_code=409,
                detail="Transcription failed. Use the retry endpoint to try again.",
            )
        return transcript

    transcript = Transcript(
        consultation_id=recording.consultation_id,
        recording_id=recording.id,
        transcript_text="",
        transcription_status="pending",
    )
    db.add(transcript)
    db.flush()
    db.add(
        AuditLog(
            user_id=current_user.id,
            action="TRANSCRIPTION_QUEUED",
            entity_type="transcript",
            entity_id=transcript.id,
            details=f"Queued transcription for recording {recording.id}",
        )
    )
    db.commit()
    db.refresh(transcript)
    background_tasks.add_task(process_transcription_job, transcript.id)
    return transcript


@router.post(
    "/{recording_id}/transcribe/retry",
    response_model=TranscriptResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def retry_transcription(
    recording_id: int,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(require_doctor_or_admin),
    db: Session = Depends(get_db),
):
    """Requeue a failed transcription without creating a duplicate transcript."""
    recording = _transcription_recording_or_404(
        db, recording_id, current_user, lock=True
    )
    transcript = _transcript_for_recording(db, recording.id, lock=True)
    if transcript is None:
        raise HTTPException(status_code=404, detail="No transcription job exists for this recording")
    if transcript.transcription_status != "failed":
        raise HTTPException(
            status_code=409,
            detail="Only failed transcriptions can be retried",
        )

    transcript.transcription_status = "pending"
    transcript.error_message = None
    db.add(
        AuditLog(
            user_id=current_user.id,
            action="TRANSCRIPTION_RETRY_QUEUED",
            entity_type="transcript",
            entity_id=transcript.id,
            details=f"Retried transcription for recording {recording.id}",
        )
    )
    db.commit()
    db.refresh(transcript)
    background_tasks.add_task(process_transcription_job, transcript.id)
    return transcript


@router.get(
    "/{recording_id}/transcription",
    response_model=TranscriptResponse,
)
def get_recording_transcription(
    recording_id: int,
    current_user: User = Depends(require_doctor_or_admin),
    db: Session = Depends(get_db),
):
    """Get transcription status and text for an authorized recording."""
    recording = _transcription_recording_or_404(db, recording_id, current_user)
    transcript = _transcript_for_recording(db, recording.id)
    if transcript is None:
        raise HTTPException(status_code=404, detail="No transcription job found")
    return transcript


@router.get("/{recording_id}", response_model=AudioRecordingResponse)
def get_recording(
    recording_id: int,
    current_user: User = Depends(require_doctor_or_admin),
    db: Session = Depends(get_db),
):
    """Retrieve recording metadata after enforcing consultation ownership."""
    return _recording_or_404(db, recording_id, current_user)


@router.get("/{recording_id}/audio")
def stream_recording(
    recording_id: int,
    current_user: User = Depends(require_doctor_or_admin),
    db: Session = Depends(get_db),
):
    """Stream private recording audio after enforcing consultation ownership."""
    recording = _recording_or_404(db, recording_id, current_user)
    try:
        storage_path = resolve_recording_path(recording.file_path)
    except InvalidStoredAudioError:
        raise HTTPException(status_code=404, detail="Audio recording file not found")
    if not storage_path.is_file():
        raise HTTPException(status_code=404, detail="Audio recording file not found")
    return FileResponse(
        storage_path,
        media_type=recording.mime_type or "application/octet-stream",
        filename=Path(recording.file_path).name,
        content_disposition_type="inline",
        headers={"Cache-Control": "private, no-store"},
    )


@router.delete("/{recording_id}", response_model=AudioRecordingResponse)
def archive_recording(
    recording_id: int,
    current_user: User = Depends(require_doctor_or_admin),
    db: Session = Depends(get_db),
):
    """Archive or permanently delete a recording according to server configuration."""
    recording = _recording_or_404(
        db, recording_id, current_user, allow_pending_deletion=True
    )
    if DELETE_MODE == "archive":
        recording.recording_status = "archived"
        log_activity(
            db,
            user_id=current_user.id,
            action="RECORDING_ARCHIVED",
            entity_type="audio_recording",
            entity_id=recording.id,
            details=f"Archived audio for consultation {recording.consultation_id}",
        )
        db.refresh(recording)
        return recording

    if recording.recording_status != "pending_deletion":
        recording.recording_status = "pending_deletion"
        log_activity(
            db,
            user_id=current_user.id,
            action="RECORDING_DELETED",
            entity_type="audio_recording",
            entity_id=recording.id,
            details=f"Deleted audio for consultation {recording.consultation_id}",
        )
    try:
        storage_path = resolve_recording_path(recording.file_path)
    except InvalidStoredAudioError:
        raise HTTPException(status_code=500, detail="Audio recording storage is unavailable")
    try:
        storage_path.unlink(missing_ok=True)
    except OSError:
        logger.exception("Unable to remove private audio recording; deletion remains pending")
        raise HTTPException(
            status_code=500,
            detail="Recording deletion is pending; retry the request later",
        )
    response = AudioRecordingResponse.model_validate(recording).model_copy(
        update={"recording_status": "deleted"}
    )
    db.delete(recording)
    db.commit()
    return response
