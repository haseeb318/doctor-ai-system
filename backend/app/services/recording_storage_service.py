"""Private recording storage lookup and content validation."""

import os
from pathlib import Path


AUDIO_CONTENT_TYPES = {
    ".wav": "audio/wav",
    ".mp3": "audio/mpeg",
    ".m4a": "audio/mp4",
    ".webm": "audio/webm",
}


class InvalidStoredAudioError(Exception):
    """Raised when a saved recording is missing or fails audio validation."""


def get_recordings_directory() -> Path:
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


def detect_audio_type(header: bytes) -> tuple[str, str] | None:
    if len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"WAVE":
        return ".wav", AUDIO_CONTENT_TYPES[".wav"]
    if header.startswith(b"\x1a\x45\xdf\xa3"):
        return ".webm", AUDIO_CONTENT_TYPES[".webm"]
    if len(header) >= 8 and header[4:8] == b"ftyp":
        return ".m4a", AUDIO_CONTENT_TYPES[".m4a"]
    if header.startswith(b"ID3") or (
        len(header) >= 2 and header[0] == 0xFF and header[1] & 0xE0 == 0xE0
    ):
        return ".mp3", AUDIO_CONTENT_TYPES[".mp3"]
    return None


def resolve_recording_path(storage_key: str) -> Path:
    if not storage_key or "/" in storage_key or "\\" in storage_key:
        raise InvalidStoredAudioError("Stored recording key is invalid.")
    storage_dir = get_recordings_directory()
    path = (storage_dir / storage_key).resolve()
    if path.parent != storage_dir:
        raise InvalidStoredAudioError("Stored recording key is invalid.")
    return path


def validate_stored_audio(storage_key: str, mime_type: str | None) -> tuple[Path, str]:
    """Revalidate the stored file before sending it to a transcription provider."""
    path = resolve_recording_path(storage_key)
    if not path.is_file():
        raise InvalidStoredAudioError("The stored recording file is unavailable.")

    try:
        max_bytes = int(os.getenv("MAX_AUDIO_UPLOAD_BYTES", str(50 * 1024 * 1024)))
    except ValueError as error:
        raise InvalidStoredAudioError("Audio upload limit is not configured correctly.") from error
    if max_bytes <= 0:
        raise InvalidStoredAudioError("Audio upload limit is not configured correctly.")

    file_size = path.stat().st_size
    if file_size == 0:
        raise InvalidStoredAudioError("The stored recording file is empty.")
    if file_size > max_bytes:
        raise InvalidStoredAudioError("The stored recording exceeds the configured size limit.")

    with path.open("rb") as audio_file:
        detected_type = detect_audio_type(audio_file.read(16))
    expected_type = AUDIO_CONTENT_TYPES.get(path.suffix.lower())
    if (
        detected_type is None
        or detected_type[0] != path.suffix.lower()
        or detected_type[1] != expected_type
        or (mime_type is not None and mime_type != detected_type[1])
    ):
        raise InvalidStoredAudioError("The stored recording is not a supported audio format.")
    return path, detected_type[1]
