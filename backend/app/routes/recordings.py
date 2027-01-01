"""Private audio recording upload and access API."""

import logging
import os
import re
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.audit_log import AuditLog
from app.models.consultation import Consultation
from app.models.recording import AudioRecording
from app.models.user import User, UserRole
from app.schemas.recording import AudioRecordingResponse
from app.services.audit_service import log_activity
from app.services.consultation_service import get_consultation_or_404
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
CONTENT_TYPES = {
    ".wav": "audio/wav",
    ".mp3": "audio/mpeg",
    ".m4a": "audio/mp4",
    ".webm": "audio/webm",
}
logger = logging.getLogger(__name__)


def _storage_directory() -> Path:
    configured_path = os.getenv("RECORDINGS_STORAGE_DIR")
    directory = (
        Path(configured_path).expanduser()
        if configured_path
        else Path(__file__).resolve().parents[2] / "storage" / "recordings"
    )
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    if os.name != "nt":
        directory.chmod(0o700)
    return directory.resolve()


def _detect_audio_type(header: bytes) -> tuple[str, str] | None:
    if len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"WAVE":
        return ".wav", CONTENT_TYPES[".wav"]
    if header.startswith(b"\x1a\x45\xdf\xa3"):
        return ".webm", CONTENT_TYPES[".webm"]
    if len(header) >= 8 and header[4:8] == b"ftyp":
        return ".m4a", CONTENT_TYPES[".m4a"]
    if header.startswith(b"ID3") or (
        len(header) >= 2 and header[0] == 0xFF and header[1] & 0xE0 == 0xE0
    ):
        return ".mp3", CONTENT_TYPES[".mp3"]
    return None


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

    storage_dir = _storage_directory()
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

        detected_type = _detect_audio_type(bytes(header))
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
    storage_dir = _storage_directory()
    storage_path = (storage_dir / recording.file_path).resolve()
    if storage_path.parent != storage_dir or not storage_path.is_file():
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
    storage_dir = _storage_directory()
    storage_path = (storage_dir / recording.file_path).resolve()
    if storage_path.parent != storage_dir:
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
