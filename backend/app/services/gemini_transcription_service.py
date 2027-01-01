"""Gemini audio transcription and background job processing."""

import logging
from google.genai import errors, types

from app.database import SessionLocal
from app.models.consultation import Consultation
from app.models.recording import AudioRecording
from app.models.transcript import Transcript
from app.services.audit_service import log_activity
from app.services.recording_storage_service import (
    InvalidStoredAudioError,
    validate_stored_audio,
)
from app.services.gemini_client_service import (
    GeminiConfigurationError,
    create_gemini_client,
    get_gemini_model,
)
from app.services.medical_extraction_service import invalidate_medical_extractions
from app.services.soap_note_service import invalidate_soap_notes

logger = logging.getLogger(__name__)

TRANSCRIPTION_PROMPT = (
    "Transcribe the provided audio accurately and preserve the actual spoken words. "
    "Do not summarize, interpret, diagnose, or add information. Do not invent unclear "
    "or inaudible words. Mark unintelligible portions clearly. Preserve the language "
    "spoken in the recording, including English, Urdu, or mixed-language speech; do "
    "not translate. Identify speaker labels only when reasonably distinguishable. "
    "Do not convert the conversation into medical notes. Return only the transcript."
)


class GeminiTranscriptionError(Exception):
    """An actionable, safe error message for a failed Gemini transcription."""


def _api_error_message(error: errors.APIError) -> str:
    code = getattr(error, "code", None)
    if code in (401, 403):
        return "Gemini rejected the configured API key or model access."
    if code == 404:
        return "The configured Gemini model is unavailable."
    if code == 429:
        return "Gemini rate limit reached. Retry the transcription later."
    if isinstance(code, int) and code >= 500:
        return "Gemini is temporarily unavailable. Retry the transcription later."
    return "Gemini could not process this recording. Check the audio and retry."


def transcribe_audio(storage_key: str, mime_type: str | None) -> str:
    """Send a validated private audio file to Gemini and return its transcript."""
    try:
        path, detected_mime_type = validate_stored_audio(storage_key, mime_type)
    except InvalidStoredAudioError as error:
        raise GeminiTranscriptionError(str(error)) from error
    try:
        model = get_gemini_model()
        with create_gemini_client() as client:
            uploaded_file = None
            try:
                uploaded_file = client.files.upload(
                    file=str(path),
                    config=types.UploadFileConfig(mime_type=detected_mime_type),
                )
                response = client.interactions.create(
                    model=model,
                    input=[
                        {"type": "text", "text": TRANSCRIPTION_PROMPT},
                        {
                            "type": "audio",
                            "uri": uploaded_file.uri,
                            "mime_type": uploaded_file.mime_type or detected_mime_type,
                        },
                    ],
                )
                transcript_text = (response.output_text or "").strip()
                if not transcript_text:
                    raise GeminiTranscriptionError(
                        "Gemini returned no transcript. Check the recording and retry."
                    )
                return transcript_text
            finally:
                if uploaded_file is not None and uploaded_file.name:
                    try:
                        client.files.delete(name=uploaded_file.name)
                    except Exception as cleanup_error:
                        logger.error(
                            "Unable to delete temporary Gemini audio upload (%s)",
                            type(cleanup_error).__name__,
                        )
    except GeminiTranscriptionError:
        raise
    except GeminiConfigurationError as error:
        raise GeminiTranscriptionError(str(error)) from error
    except errors.APIError as error:
        logger.warning("Gemini transcription API request failed (status=%s)", error.code)
        raise GeminiTranscriptionError(_api_error_message(error)) from error
    except Exception as error:
        error_type = type(error).__name__
        if "Timeout" in error_type:
            message = "Gemini transcription timed out. Retry the transcription."
        else:
            message = "Gemini transcription failed. Retry the transcription."
        logger.warning("Gemini transcription request failed (%s)", error_type)
        raise GeminiTranscriptionError(message) from error


def process_transcription_job(transcript_id: int) -> None:
    """Process a pending transcript outside the API request and persist its result."""
    db = SessionLocal()
    try:
        transcript = db.get(Transcript, transcript_id)
        if transcript is None or transcript.transcription_status != "pending":
            return

        transcript.transcription_status = "processing"
        transcript.error_message = None
        db.commit()

        recording = db.get(AudioRecording, transcript.recording_id)
        if recording is None or recording.recording_status != "uploaded":
            raise GeminiTranscriptionError("The recording is no longer available for transcription.")

        transcript_text = transcribe_audio(recording.file_path, recording.mime_type)
        transcript = db.get(Transcript, transcript_id)
        if transcript is None:
            return
        transcript.transcript_text = transcript_text
        transcript.corrected_text = None
        transcript.language = None
        transcript.error_message = None
        transcript.transcription_status = "completed"
        invalidate_medical_extractions(db, transcript.consultation_id)
        invalidate_soap_notes(db, transcript.consultation_id)
        from app.services.prescription_service import invalidate_prescription_drafts

        invalidate_prescription_drafts(db, transcript.consultation_id)
        db.commit()
        _audit_transcription(db, transcript, "TRANSCRIPTION_COMPLETED")
    except GeminiTranscriptionError as error:
        _mark_transcription_failed(db, transcript_id, str(error))
    except Exception as error:
        db.rollback()
        logger.error(
            "Unexpected transcription job failure id=%s (%s)",
            transcript_id,
            type(error).__name__,
        )
        _mark_transcription_failed(
            db,
            transcript_id,
            "Transcription failed unexpectedly. Retry the transcription.",
        )
    finally:
        db.close()


def _audit_transcription(db, transcript: Transcript, action: str) -> None:
    try:
        doctor_id = db.query(Consultation.doctor_id).filter(
            Consultation.id == transcript.consultation_id
        ).scalar()
        log_activity(
            db,
            user_id=doctor_id,
            action=action,
            entity_type="transcript",
            entity_id=transcript.id,
            details=f"{action.replace('_', ' ').title()} for consultation {transcript.consultation_id}",
        )
    except Exception as error:
        logger.error(
            "Unable to audit transcription id=%s (%s)",
            transcript.id,
            type(error).__name__,
        )


def _mark_transcription_failed(db, transcript_id: int, message: str) -> None:
    db.rollback()
    transcript = db.get(Transcript, transcript_id)
    if transcript is None:
        return
    transcript.transcription_status = "failed"
    transcript.error_message = message[:1000]
    try:
        db.commit()
        _audit_transcription(db, transcript, "TRANSCRIPTION_FAILED")
    except Exception as error:
        db.rollback()
        logger.error(
            "Unable to persist failed transcription state id=%s (%s)",
            transcript_id,
            type(error).__name__,
        )
