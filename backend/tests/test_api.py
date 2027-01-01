"""Comprehensive API tests using pytest and FastAPI TestClient.

Runs against an isolated in-memory SQLite database with foreign keys enabled
so tests never modify PostgreSQL production/development data.
"""

import os
from pathlib import Path

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

# Ensure JWT secret is configured for test runs even without .env
os.environ.setdefault("JWT_SECRET_KEY", "test-only-secret-key-for-automated-pytest-suite-123456")

from app.database import Base, get_db
from app.main import app
from app.models.audit_log import AuditLog
from app.models.medical_extraction import MedicalExtraction
from app.models.prescription import PrescriptionItem
from app.models.recording import AudioRecording
from app.models.transcript import Transcript
from app.models.user import User, UserRole
from app.schemas.medical_extraction import MedicalExtractionData
from app.schemas.soap_note import SoapNoteContent
from app.schemas.prescription import PrescriptionGenerationContent
from app.services.medical_extraction_service import (
    MedicalExtractionError,
    parse_extraction_response,
)
from app.services.soap_note_service import SoapGenerationError
from app.utils.security import hash_password


@pytest.fixture()
def test_context(monkeypatch, tmp_path):
    """Provide an isolated TestClient and database session per test."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def _enable_fk(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    monkeypatch.setenv("RECORDINGS_STORAGE_DIR", str(tmp_path / "recordings"))
    monkeypatch.setattr(
        "app.services.gemini_transcription_service.SessionLocal",
        TestingSessionLocal,
    )
    monkeypatch.setattr(
        "app.services.medical_extraction_service.SessionLocal",
        TestingSessionLocal,
    )
    monkeypatch.setattr(
        "app.services.soap_note_service.SessionLocal",
        TestingSessionLocal,
    )
    monkeypatch.setattr(
        "app.services.prescription_service.SessionLocal",
        TestingSessionLocal,
    )

    def _override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as client:
        yield client, TestingSessionLocal

    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def _register_and_login(client: TestClient, full_name: str, email: str, password: str = "StrongPass123!"):
    reg = client.post(
        "/api/auth/register",
        json={"full_name": full_name, "email": email, "password": password},
    )
    assert reg.status_code == 201, reg.text
    login = client.post("/api/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200, login.text
    data = login.json()
    headers = {"Authorization": f"Bearer {data['access_token']}"}
    return data["user"], headers


def test_register_login_and_current_user(test_context):
    client, _ = test_context

    reg = client.post(
        "/api/auth/register",
        json={
            "full_name": "Dr. Test One",
            "email": "dr.one@example.com",
            "password": "StrongPass123!",
        },
    )
    assert reg.status_code == 201
    user_data = reg.json()
    assert user_data["role"] == "doctor"
    assert "hashed_password" not in user_data

    # Duplicate email rejected
    dup = client.post(
        "/api/auth/register",
        json={
            "full_name": "Dr. Test Dup",
            "email": "dr.one@example.com",
            "password": "StrongPass123!",
        },
    )
    assert dup.status_code == 409

    # Valid login
    login = client.post(
        "/api/auth/login",
        json={"email": "dr.one@example.com", "password": "StrongPass123!"},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Current user endpoint
    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["email"] == "dr.one@example.com"

    # Swagger OAuth2 form login
    form_login = client.post(
        "/api/auth/token",
        data={"username": "dr.one@example.com", "password": "StrongPass123!"},
    )
    assert form_login.status_code == 200
    assert form_login.json()["token_type"] == "bearer"

    # Logout audit event
    logout = client.post("/api/auth/logout", headers=headers)
    assert logout.status_code == 200


def test_invalid_login_and_protected_routes(test_context):
    client, _ = test_context

    # Protected route without token
    assert client.get("/api/patients").status_code == 401
    assert client.get("/api/dashboard/summary").status_code == 401
    assert client.get("/api/auth/me").status_code == 401

    # Invalid login
    _register_and_login(client, "Dr. Valid", "valid@example.com")
    bad = client.post(
        "/api/auth/login",
        json={"email": "valid@example.com", "password": "WrongPassword"},
    )
    assert bad.status_code == 401


def test_admin_only_user_management(test_context):
    client, session_factory = test_context
    _, doctor_headers = _register_and_login(client, "Dr. Regular", "regular@example.com")
    assert client.get("/api/users", headers=doctor_headers).status_code == 403

    # Seed an admin directly in the isolated test DB
    db = session_factory()
    admin = User(
        full_name="System Admin",
        email="admin@example.com",
        hashed_password=hash_password("AdminPass123!"),
        role=UserRole.ADMIN,
        is_active=True,
    )
    db.add(admin)
    db.commit()
    db.close()

    admin_login = client.post(
        "/api/auth/login",
        json={"email": "admin@example.com", "password": "AdminPass123!"},
    )
    admin_headers = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}
    users_resp = client.get("/api/users", headers=admin_headers)
    assert users_resp.status_code == 200
    assert len(users_resp.json()) == 2


def test_patient_crud_and_safe_deletion(test_context):
    client, _ = test_context
    doctor, headers = _register_and_login(client, "Dr. Patient", "dr.patient@example.com")

    create_resp = client.post(
        "/api/patients",
        headers=headers,
        json={
            "full_name": "Jane Test",
            "date_of_birth": "1990-05-14",
            "gender": "Female",
            "phone": "555-0100",
            "email": "jane.test@example.com",
            "allergies": "Penicillin",
        },
    )
    assert create_resp.status_code == 201
    patient_id = create_resp.json()["id"]

    # Search & pagination
    list_resp = client.get("/api/patients?search=Jane&skip=0&limit=10", headers=headers)
    assert list_resp.status_code == 200
    assert list_resp.json()["total"] == 1

    # Update
    upd = client.put(
        f"/api/patients/{patient_id}",
        headers=headers,
        json={"phone": "555-0199"},
    )
    assert upd.status_code == 200
    assert upd.json()["phone"] == "555-0199"

    # Link a consultation, then ensure safe deletion blocks deleting patient
    con = client.post(
        "/api/consultations",
        headers=headers,
        json={
            "patient_id": patient_id,
            "doctor_id": doctor["id"],
            "chief_complaint": "Fever",
        },
    )
    assert con.status_code == 201
    del_blocked = client.delete(f"/api/patients/{patient_id}", headers=headers)
    assert del_blocked.status_code == 409

    # Unlinked patient can be safely deleted
    p2 = client.post(
        "/api/patients",
        headers=headers,
        json={
            "full_name": "Temp Patient",
            "date_of_birth": "1995-01-01",
            "gender": "Male",
            "phone": "555-0200",
        },
    )
    del_ok = client.delete(f"/api/patients/{p2.json()['id']}", headers=headers)
    assert del_ok.status_code == 200


def test_consultation_crud_and_authorization_isolation(test_context):
    client, _ = test_context
    doc1, h1 = _register_and_login(client, "Dr. One", "doc1@example.com")
    _, h2 = _register_and_login(client, "Dr. Two", "doc2@example.com")

    p = client.post(
        "/api/patients",
        headers=h1,
        json={
            "full_name": "Alex Demo",
            "date_of_birth": "1985-03-10",
            "gender": "Male",
            "phone": "555-0300",
        },
    ).json()

    con = client.post(
        "/api/consultations",
        headers=h1,
        json={
            "patient_id": p["id"],
            "doctor_id": doc1["id"],
            "chief_complaint": "Persistent cough",
        },
    )
    assert con.status_code == 201
    con_id = con.json()["id"]

    # Another doctor cannot read or modify doc1's consultation
    assert client.get(f"/api/consultations/{con_id}", headers=h2).status_code == 403
    assert (
        client.patch(
            f"/api/consultations/{con_id}/status",
            headers=h2,
            json={"status": "in_progress"},
        ).status_code
        == 403
    )

    # Valid transitions: created -> in_progress -> completed
    s1 = client.patch(
        f"/api/consultations/{con_id}/status",
        headers=h1,
        json={"status": "in_progress"},
    )
    assert s1.status_code == 200
    assert s1.json()["status"] == "in_progress"

    s2 = client.patch(
        f"/api/consultations/{con_id}/status",
        headers=h1,
        json={"status": "completed"},
    )
    assert s2.status_code == 200

    # Invalid backward transition completed -> created rejected
    bad_transition = client.patch(
        f"/api/consultations/{con_id}/status",
        headers=h1,
        json={"status": "created"},
    )
    assert bad_transition.status_code == 400


def test_clinical_notes_and_prescriptions_approval_workflow(test_context):
    client, session_factory = test_context
    doc, headers = _register_and_login(client, "Dr. Clinical", "clinical@example.com")
    _, other_headers = _register_and_login(client, "Dr. Other", "other@example.com")

    p = client.post(
        "/api/patients",
        headers=headers,
        json={
            "full_name": "Sam Sample",
            "date_of_birth": "1992-07-22",
            "gender": "Other",
            "phone": "555-0400",
        },
    ).json()
    con = client.post(
        "/api/consultations",
        headers=headers,
        json={
            "patient_id": p["id"],
            "doctor_id": doc["id"],
            "chief_complaint": "Headache",
        },
    ).json()

    # Clinical note draft -> update -> approve -> immutable
    note = client.post(
        "/api/clinical-notes",
        headers=headers,
        json={
            "consultation_id": con["id"],
            "doctor_id": doc["id"],
            "subjective": "Initial subjective",
            "objective": "Initial objective",
            "assessment": "Initial assessment",
            "plan": "Initial plan",
        },
    )
    assert note.status_code == 201
    note_id = note.json()["id"]
    assert note.json()["status"] == "draft"
    assert note.json()["approved_at"] is None

    # Unauthorized doctor cannot approve or edit
    assert client.post(f"/api/clinical-notes/{note_id}/approve", headers=other_headers).status_code == 403

    upd_note = client.put(
        f"/api/clinical-notes/{note_id}",
        headers=headers,
        json={"plan": "Updated draft plan"},
    )
    assert upd_note.status_code == 200

    approved_note = client.post(f"/api/clinical-notes/{note_id}/approve", headers=headers)
    assert approved_note.status_code == 200
    assert approved_note.json()["status"] == "approved"
    assert approved_note.json()["approved_at"] is not None

    # Approved note cannot be silently overwritten
    locked_note = client.put(
        f"/api/clinical-notes/{note_id}",
        headers=headers,
        json={"plan": "Should fail"},
    )
    assert locked_note.status_code == 409

    # Prescription draft -> add item -> update item -> approve -> immutable -> cancel
    rx = client.post(
        "/api/prescriptions",
        headers=headers,
        json={
            "consultation_id": con["id"],
            "doctor_id": doc["id"],
            "patient_id": p["id"],
            "instructions": "Take as directed",
            "items": [
                {
                    "medicine_name": "Cetirizine",
                    "strength": "10mg",
                    "dosage": "1 tablet",
                    "frequency": "Once daily",
                    "duration": "5 days",
                    "route": "Oral",
                }
            ],
        },
    )
    assert rx.status_code == 201
    rx_id = rx.json()["id"]
    assert len(rx.json()["items"]) == 1

    new_item = client.post(
        f"/api/prescriptions/{rx_id}/items",
        headers=headers,
        json={
            "medicine_name": "Saline Spray",
            "dosage": "2 sprays",
            "frequency": "Twice daily",
        },
    )
    assert new_item.status_code == 201
    item_id = new_item.json()["id"]
    assert new_item.json()["missing_fields"] == []

    # Older/manual prescription rows may not have populated the Step 9 field.
    db = session_factory()
    db.query(PrescriptionItem).filter(PrescriptionItem.id == item_id).update(
        {PrescriptionItem.missing_fields: None}
    )
    db.commit()
    db.close()
    listed = client.get("/api/prescriptions?limit=100", headers=headers)
    assert listed.status_code == 200
    listed_item = next(
        item for rx_item in listed.json() if rx_item["id"] == rx_id for item in rx_item["items"]
        if item["id"] == item_id
    )
    assert listed_item["missing_fields"] == []

    upd_item = client.put(
        f"/api/prescriptions/{rx_id}/items/{item_id}",
        headers=headers,
        json={"duration": "7 days"},
    )
    assert upd_item.status_code == 200
    assert upd_item.json()["duration"] == "7 days"

    approved_rx = client.post(f"/api/prescriptions/{rx_id}/approve", headers=headers)
    assert approved_rx.status_code == 200
    assert approved_rx.json()["status"] == "approved"

    # Cannot modify approved prescription
    assert (
        client.put(
            f"/api/prescriptions/{rx_id}",
            headers=headers,
            json={"instructions": "Overwrite"},
        ).status_code
        == 409
    )

    # Dashboard summary reflects real DB stats
    summary = client.get("/api/dashboard/summary", headers=headers)
    assert summary.status_code == 200
    s = summary.json()
    assert s["total_patients"] == 1
    assert s["total_consultations"] == 1
    assert s["notes_pending_approval"] == 0
    assert s["approved_prescriptions_count"] == 1

    # Recording upload stores private audio and enforces consultation ownership
    rec = client.post(
        "/api/recordings/upload",
        headers=headers,
        data={"consultation_id": str(con["id"]), "duration_seconds": "2.5"},
        files={"file": ("test.webm", b"\x1a\x45\xdf\xa3audio data", "audio/webm")},
    )
    assert rec.status_code == 201
    recording_data = rec.json()
    assert recording_data["consultation_id"] == con["id"]
    assert recording_data["file_size"] == len(b"\x1a\x45\xdf\xa3audio data")
    assert recording_data["mime_type"] == "audio/webm"
    assert "file_path" not in recording_data
    rec_id = recording_data["id"]
    assert client.post(
        "/api/recordings/upload",
        data={"consultation_id": str(con["id"])},
        files={"file": ("test.webm", b"\x1a\x45\xdf\xa3audio data", "audio/webm")},
    ).status_code == 401
    assert client.post(
        "/api/recordings/upload",
        headers=other_headers,
        data={"consultation_id": str(con["id"])},
        files={"file": ("test.webm", b"\x1a\x45\xdf\xa3audio data", "audio/webm")},
    ).status_code == 403
    assert client.get(f"/api/recordings/{rec_id}", headers=other_headers).status_code == 403
    assert client.get(f"/api/recordings/{rec_id}/audio", headers=other_headers).status_code == 403
    assert client.get(
        f"/api/recordings?consultation_id={con['id']}", headers=headers
    ).json()[0]["id"] == rec_id
    streamed = client.get(f"/api/recordings/{rec_id}/audio", headers=headers)
    assert streamed.status_code == 200
    assert streamed.content == b"\x1a\x45\xdf\xa3audio data"
    assert streamed.headers["content-type"].startswith("audio/webm")
    assert streamed.headers["cache-control"] == "private, no-store"

    tr = client.post(
        "/api/transcripts",
        headers=headers,
        json={
            "consultation_id": con["id"],
            "recording_id": rec_id,
            "transcript_text": "Sample placeholder transcript.",
            "language": "en",
        },
    )
    assert tr.status_code == 201
    assert client.get(f"/api/transcripts/{tr.json()['id']}", headers=other_headers).status_code == 403
    corrected_text = "Doctor-corrected transcript."
    corrected = client.put(
        f"/api/transcripts/{tr.json()['id']}",
        headers=headers,
        json={"corrected_text": corrected_text},
    )
    assert corrected.status_code == 200
    assert corrected.json()["transcript_text"] == "Sample placeholder transcript."
    assert corrected.json()["corrected_text"] == corrected_text
    assert client.put(
        f"/api/transcripts/{tr.json()['id']}",
        headers=other_headers,
        json={"corrected_text": "Unauthorized correction"},
    ).status_code == 403

    archived = client.delete(f"/api/recordings/{rec_id}", headers=headers)
    assert archived.status_code == 200
    assert archived.json()["recording_status"] == "archived"
    assert client.get(f"/api/recordings/{rec_id}/audio", headers=headers).status_code == 404
    assert client.get(
        f"/api/recordings?consultation_id={con['id']}", headers=headers
    ).json() == []

    # Cancel prescription preserves record
    cancelled_rx = client.post(f"/api/prescriptions/{rx_id}/cancel", headers=headers)
    assert cancelled_rx.status_code == 200
    assert cancelled_rx.json()["status"] == "cancelled"

    # Verify audit logs were written
    db = session_factory()
    actions = {row.action for row in db.query(AuditLog).all()}
    db.close()
    assert "USER_LOGIN" in actions
    assert "PATIENT_CREATED" in actions
    assert "CONSULTATION_CREATED" in actions
    assert "CLINICAL_NOTE_APPROVED" in actions
    assert "PRESCRIPTION_APPROVED" in actions
    assert "PRESCRIPTION_CANCELLED" in actions


def test_recording_upload_rejects_invalid_and_empty_files(test_context, monkeypatch):
    client, session_factory = test_context
    doctor, headers = _register_and_login(client, "Dr. Audio", "audio@example.com")
    patient = client.post(
        "/api/patients",
        headers=headers,
        json={
            "full_name": "Audio Patient",
            "date_of_birth": "1988-04-12",
            "gender": "Other",
            "phone": "555-0500",
        },
    ).json()
    consultation = client.post(
        "/api/consultations",
        headers=headers,
        json={
            "patient_id": patient["id"],
            "doctor_id": doctor["id"],
            "chief_complaint": "Audio validation",
        },
    ).json()
    url = "/api/recordings/upload"
    form_data = {"consultation_id": str(consultation["id"])}

    invalid_extension = client.post(
        url, headers=headers, data=form_data,
        files={"file": ("note.txt", b"not audio", "text/plain")},
    )
    assert invalid_extension.status_code == 415

    invalid_content = client.post(
        url, headers=headers, data=form_data,
        files={"file": ("note.wav", b"not audio", "audio/wav")},
    )
    assert invalid_content.status_code == 415

    empty_file = client.post(
        url, headers=headers, data=form_data,
        files={"file": ("empty.webm", b"", "audio/webm")},
    )
    assert empty_file.status_code == 400

    monkeypatch.setattr("app.routes.recordings.MAX_UPLOAD_BYTES", 8)
    oversized = client.post(
        url, headers=headers, data=form_data,
        files={"file": ("large.webm", b"\x1a\x45\xdf\xa3" + b"x" * 9, "audio/webm")},
    )
    assert oversized.status_code == 413

    storage_dir = Path(os.environ["RECORDINGS_STORAGE_DIR"])
    assert list(storage_dir.iterdir()) == []
    db = session_factory()
    assert db.query(AudioRecording).count() == 0
    db.close()

    monkeypatch.setattr("app.routes.recordings.MAX_UPLOAD_BYTES", 16)
    monkeypatch.setattr("app.routes.recordings.DELETE_MODE", "delete")
    valid_audio = b"\x1a\x45\xdf\xa3audio"
    uploaded = client.post(
        url, headers=headers, data=form_data,
        files={"file": ("saved.webm", valid_audio, "audio/webm")},
    )
    assert uploaded.status_code == 201
    assert len(list(storage_dir.iterdir())) == 1

    deleted = client.delete(f"/api/recordings/{uploaded.json()['id']}", headers=headers)
    assert deleted.status_code == 200
    assert deleted.json()["recording_status"] == "deleted"
    assert list(storage_dir.iterdir()) == []
    assert client.get(
        f"/api/recordings/{uploaded.json()['id']}", headers=headers
    ).status_code == 404
    db = session_factory()
    assert db.query(AudioRecording).count() == 0
    db.close()

    supported_samples = [
        ("sample.wav", b"RIFF\x04\x00\x00\x00WAVEdata", "audio/wav"),
        ("sample.mp3", b"ID3audio", "audio/mpeg"),
        ("sample.m4a", b"\x00\x00\x00\x18ftypM4A ", "audio/mp4"),
        ("sample.webm", b"\x1a\x45\xdf\xa3audio", "audio/webm"),
    ]
    for filename, content, expected_type in supported_samples:
        response = client.post(
            url, headers=headers, data=form_data,
            files={"file": (filename, content, expected_type)},
        )
        assert response.status_code == 201
        assert response.json()["mime_type"] == expected_type


def test_transcription_jobs_require_access_and_retry_failed_jobs(test_context, monkeypatch):
    client, _ = test_context
    doctor, headers = _register_and_login(client, "Dr. Transcript", "transcript@example.com")
    _, other_headers = _register_and_login(client, "Dr. Other Transcript", "other-transcript@example.com")
    patient = client.post(
        "/api/patients",
        headers=headers,
        json={
            "full_name": "Transcript Patient",
            "date_of_birth": "1990-08-12",
            "gender": "Other",
            "phone": "555-0600",
        },
    ).json()
    consultation = client.post(
        "/api/consultations",
        headers=headers,
        json={
            "patient_id": patient["id"],
            "doctor_id": doctor["id"],
            "chief_complaint": "Transcription access check",
        },
    ).json()
    uploaded = client.post(
        "/api/recordings/upload",
        headers=headers,
        data={"consultation_id": str(consultation["id"])},
        files={"file": ("visit.webm", b"\x1a\x45\xdf\xa3audio", "audio/webm")},
    )
    assert uploaded.status_code == 201
    recording_id = uploaded.json()["id"]

    transcription_url = f"/api/recordings/{recording_id}/transcription"
    start_url = f"/api/recordings/{recording_id}/transcribe"
    retry_url = f"{start_url}/retry"
    assert client.get(transcription_url, headers=headers).status_code == 404
    assert client.post(start_url, headers=other_headers).status_code == 403
    assert client.post(retry_url, headers=other_headers).status_code == 403

    monkeypatch.setenv("GEMINI_API_KEY", "")
    queued = client.post(start_url, headers=headers)
    assert queued.status_code == 202
    assert queued.json()["transcription_status"] == "pending"

    failed = client.get(transcription_url, headers=headers)
    assert failed.status_code == 200
    assert failed.json()["transcription_status"] == "failed"
    assert "not configured" in failed.json()["error_message"]
    assert failed.json()["transcript_text"] == ""

    retried = client.post(retry_url, headers=headers)
    assert retried.status_code == 202
    assert retried.json()["transcription_status"] == "pending"
    assert client.get(transcription_url, headers=headers).json()["transcription_status"] == "failed"
    assert client.post(start_url, headers=headers).status_code == 409


def test_medical_extraction_persists_corrections_and_invalidates_on_transcript_edit(
    test_context,
    monkeypatch,
):
    client, session_factory = test_context
    doctor, headers = _register_and_login(client, "Dr. Extract", "extract@example.com")
    _, other_headers = _register_and_login(client, "Dr. Other", "other-extract@example.com")
    patient = client.post(
        "/api/patients",
        headers=headers,
        json={
            "full_name": "Extraction Patient",
            "date_of_birth": "1990-08-12",
            "gender": "Other",
            "phone": "555-0700",
        },
    ).json()
    consultation = client.post(
        "/api/consultations",
        headers=headers,
        json={
            "patient_id": patient["id"],
            "doctor_id": doctor["id"],
            "chief_complaint": "Medical extraction access and versioning",
        },
    ).json()
    consultation_id = consultation["id"]
    extract_url = f"/api/consultations/{consultation_id}/extract-medical-info"
    result_url = f"/api/consultations/{consultation_id}/medical-extraction"

    assert client.post(extract_url, headers=headers).status_code == 409

    original_text = (
        "Patient reports a moderate headache for three days and denies fever. "
        "Patient currently takes metformin; no dosage was stated."
    )
    transcript = client.post(
        "/api/transcripts",
        headers=headers,
        json={
            "consultation_id": consultation_id,
            "transcript_text": original_text,
            "transcription_status": "completed",
        },
    )
    assert transcript.status_code == 201
    transcript_id = transcript.json()["id"]
    assert client.post(extract_url, headers=other_headers).status_code == 403
    assert client.get(result_url, headers=other_headers).status_code == 403

    generated_data = MedicalExtractionData.model_validate(
        {
            "chief_complaint": {
                "value": "Headache",
                "source": "Patient-reported",
                "context": "Patient's stated primary concern.",
            },
            "symptoms": [
                {
                    "name": "Headache",
                    "duration": "three days",
                    "severity": "moderate",
                    "status": "Present",
                    "source": "Patient-reported",
                },
                {
                    "name": "Fever",
                    "status": "Absent",
                    "source": "Patient-reported",
                    "context": "Patient denies fever.",
                },
            ],
            "current_medications": [
                {
                    "name": "metformin",
                    "status": "Current",
                    "dosage": None,
                    "source": "Patient-reported",
                }
            ],
            "missing_information": ["Medication dosage"],
        }
    )
    processed_transcripts = []

    def extract_saved_text(text):
        processed_transcripts.append(text)
        return generated_data

    monkeypatch.setattr(
        "app.services.medical_extraction_service.extract_medical_information",
        extract_saved_text,
    )
    queued = client.post(extract_url, headers=headers)
    assert queued.status_code == 202
    first_id = queued.json()["id"]
    assert queued.json()["transcript_id"] == transcript_id

    result = client.get(result_url, headers=headers)
    assert result.status_code == 200
    assert result.json()["extraction_status"] == "completed"
    assert result.json()["source_transcript_text"] == original_text
    assert result.json()["extracted_data"]["symptoms"][1]["status"] == "Absent"
    assert result.json()["extracted_data"]["current_medications"][0]["dosage"] is None
    assert processed_transcripts == [original_text]

    duplicate = client.post(extract_url, headers=headers)
    assert duplicate.status_code == 202
    assert duplicate.json()["id"] == first_id

    corrected_data = result.json()["extracted_data"]
    corrected_data["symptoms"][0]["severity"] = "mild"
    corrected = client.put(
        f"/api/medical-extractions/{first_id}",
        headers=headers,
        json={"corrected_data": corrected_data},
    )
    assert corrected.status_code == 200
    assert corrected.json()["extracted_data"]["symptoms"][0]["severity"] == "moderate"
    assert corrected.json()["corrected_data"]["symptoms"][0]["severity"] == "mild"

    updated_text = "Patient reports a mild headache for three days and denies fever."
    transcript_update = client.put(
        f"/api/transcripts/{transcript_id}",
        headers=headers,
        json={"corrected_text": updated_text},
    )
    assert transcript_update.status_code == 200
    outdated = client.get(result_url, headers=headers)
    assert outdated.json()["is_outdated"] is True
    assert client.put(
        f"/api/medical-extractions/{first_id}",
        headers=headers,
        json={"corrected_data": corrected_data},
    ).status_code == 409

    regenerated = client.post(extract_url, headers=headers)
    assert regenerated.status_code == 202
    assert regenerated.json()["id"] != first_id
    latest = client.get(result_url, headers=headers)
    assert latest.json()["extraction_status"] == "completed"
    assert latest.json()["source_transcript_text"] == updated_text
    assert latest.json()["is_outdated"] is False
    assert processed_transcripts == [original_text, updated_text]

    db = session_factory()
    previous = db.get(MedicalExtraction, first_id)
    assert previous.is_outdated is True
    assert previous.extracted_data["symptoms"][0]["severity"] == "moderate"
    assert previous.corrected_data["symptoms"][0]["severity"] == "mild"
    db.close()


def test_medical_extraction_failure_and_response_validation(test_context, monkeypatch):
    client, session_factory = test_context
    doctor, headers = _register_and_login(client, "Dr. Extraction Failure", "extract-fail@example.com")
    patient = client.post(
        "/api/patients",
        headers=headers,
        json={
            "full_name": "Failure Patient",
            "date_of_birth": "1990-08-12",
            "gender": "Other",
            "phone": "555-0800",
        },
    ).json()
    consultation = client.post(
        "/api/consultations",
        headers=headers,
        json={
            "patient_id": patient["id"],
            "doctor_id": doctor["id"],
            "chief_complaint": "Gemini configuration failure",
        },
    ).json()
    consultation_id = consultation["id"]
    db = session_factory()
    empty_transcript = Transcript(
        consultation_id=consultation_id,
        transcript_text="",
        transcription_status="completed",
    )
    db.add(empty_transcript)
    db.commit()
    empty_transcript_id = empty_transcript.id
    db.close()
    assert client.post(
        f"/api/consultations/{consultation_id}/extract-medical-info",
        headers=headers,
    ).status_code == 422
    db = session_factory()
    db.delete(db.get(Transcript, empty_transcript_id))
    db.commit()
    db.close()

    client.post(
        "/api/transcripts",
        headers=headers,
        json={
            "consultation_id": consultation_id,
            "transcript_text": "Synthetic transcript for failure-path testing.",
        },
    )
    monkeypatch.setenv("GEMINI_API_KEY", "")

    queued = client.post(
        f"/api/consultations/{consultation_id}/extract-medical-info",
        headers=headers,
    )
    assert queued.status_code == 202
    failed = client.get(
        f"/api/consultations/{consultation_id}/medical-extraction",
        headers=headers,
    )
    assert failed.status_code == 200
    assert failed.json()["extraction_status"] == "failed"
    assert "not configured" in failed.json()["error_message"]

    parsed = parse_extraction_response(
        '{"symptoms":[{"name":"fever","status":"Absent",'
        '"source":"Patient-reported","context":"Denies fever."}]}'
    )
    assert parsed.symptoms[0].status == "Absent"
    with pytest.raises(MedicalExtractionError):
        parse_extraction_response('{"diagnosis":"invented"}')
    with pytest.raises(MedicalExtractionError):
        parse_extraction_response("")


def test_soap_generation_edit_approval_pdf_and_source_invalidation(test_context, monkeypatch):
    client, session_factory = test_context
    doctor, headers = _register_and_login(client, "Dr. SOAP", "soap@example.com")
    _, other_headers = _register_and_login(client, "Dr. Other SOAP", "other-soap@example.com")
    patient = client.post(
        "/api/patients",
        headers=headers,
        json={
            "full_name": "SOAP Patient",
            "date_of_birth": "1988-06-01",
            "gender": "Other",
            "phone": "555-0900",
        },
    ).json()
    consultation = client.post(
        "/api/consultations",
        headers=headers,
        json={
            "patient_id": patient["id"],
            "doctor_id": doctor["id"],
            "chief_complaint": "SOAP authorization and versioning",
        },
    ).json()
    consultation_id = consultation["id"]
    transcript = client.post(
        "/api/transcripts",
        headers=headers,
        json={
            "consultation_id": consultation_id,
            "transcript_text": "Patient reports headache. Doctor documents no fever.",
            "transcription_status": "completed",
        },
    )
    transcript_id = transcript.json()["id"]
    extraction_data = MedicalExtractionData.model_validate(
        {
            "chief_complaint": {"value": "Headache", "source": "Patient-reported"},
            "symptoms": [{"name": "Headache", "source": "Patient-reported"}],
        }
    )
    monkeypatch.setattr(
        "app.services.medical_extraction_service.extract_medical_information",
        lambda _text: extraction_data,
    )
    monkeypatch.setattr(
        "app.services.medical_extraction_service.get_gemini_model",
        lambda: "test-gemini",
    )
    extraction = client.post(
        f"/api/consultations/{consultation_id}/extract-medical-info",
        headers=headers,
    )
    assert extraction.status_code == 202

    original_soap = SoapNoteContent.model_validate(
        {
            "subjective": {
                "chief_complaint": "Headache",
                "symptoms": [{"text": "Headache", "source": "Patient-reported"}],
            },
            "objective": {
                "other_findings": [{"text": "No fever documented.", "source": "Doctor-reported"}],
            },
            "assessment": {"clinical_impression": "No diagnosis documented."},
            "plan": {},
            "review_required": True,
        }
    )
    monkeypatch.setattr(
        "app.services.soap_note_service.get_gemini_model",
        lambda: "test-gemini",
    )
    monkeypatch.setattr(
        "app.services.soap_note_service.generate_soap_content",
        lambda _text, _extraction: original_soap,
    )

    generate_url = f"/api/consultations/{consultation_id}/generate-soap"
    result_url = f"/api/consultations/{consultation_id}/soap-note"
    assert client.post(generate_url, headers=other_headers).status_code == 403
    assert client.get(result_url, headers=other_headers).status_code == 403
    generated = client.post(generate_url, headers=headers)
    assert generated.status_code == 202, generated.text
    note_id = generated.json()["id"]
    result = client.get(result_url, headers=headers)
    assert result.status_code == 200
    assert result.json()["generation_status"] == "completed"
    assert result.json()["transcript_id"] == transcript_id
    assert result.json()["generated_soap"]["subjective"]["chief_complaint"] == "Headache"

    def fail_soap_generation(_text, _extraction):
        raise SoapGenerationError("Gemini is temporarily unavailable.")

    monkeypatch.setattr(
        "app.services.soap_note_service.generate_soap_content",
        fail_soap_generation,
    )
    failed_job = client.post(
        f"/api/soap-notes/{note_id}/regenerate",
        headers=headers,
    )
    assert failed_job.status_code == 202
    failed_note = client.get(
        f"/api/clinical-notes/{failed_job.json()['id']}",
        headers=headers,
    )
    assert failed_note.json()["generation_status"] == "failed"
    assert failed_note.json()["generated_soap"] is None
    assert "temporarily unavailable" in failed_note.json()["generation_error"]
    monkeypatch.setattr(
        "app.services.soap_note_service.generate_soap_content",
        lambda _text, _extraction: original_soap,
    )
    retried_job = client.post(
        f"/api/soap-notes/{failed_job.json()['id']}/regenerate",
        headers=headers,
    )
    assert retried_job.status_code == 202
    assert retried_job.json()["id"] != failed_job.json()["id"]
    assert client.get(
        f"/api/clinical-notes/{retried_job.json()['id']}",
        headers=headers,
    ).json()["generation_status"] == "completed"

    corrected = original_soap.model_dump(mode="json")
    corrected["subjective"]["chief_complaint"] = "Corrected headache description"
    updated = client.put(
        f"/api/clinical-notes/{note_id}",
        headers=headers,
        json={"soap_content": corrected, "review_status": "draft"},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["generated_soap"]["subjective"]["chief_complaint"] == "Headache"
    assert updated.json()["corrected_soap"]["subjective"]["chief_complaint"] == (
        "Corrected headache description"
    )
    assert client.post(f"/api/clinical-notes/{note_id}/approve", headers=headers).status_code == 409

    under_review = client.put(
        f"/api/clinical-notes/{note_id}",
        headers=headers,
        json={"review_status": "under_review"},
    )
    assert under_review.status_code == 200
    draft_pdf = client.get(f"/api/clinical-notes/{note_id}/pdf", headers=headers)
    assert draft_pdf.status_code == 200
    assert draft_pdf.headers["content-type"] == "application/pdf"
    assert draft_pdf.content.startswith(b"%PDF")
    audit_db = session_factory()
    assert audit_db.query(AuditLog).filter_by(
        action="CLINICAL_NOTE_PDF_DOWNLOADED",
        entity_id=note_id,
        user_id=doctor["id"],
    ).count() == 1
    audit_db.close()

    approved = client.post(f"/api/clinical-notes/{note_id}/approve", headers=headers)
    assert approved.status_code == 200, approved.text
    assert approved.json()["status"] == "approved"
    assert approved.json()["approved_by_user_id"] == doctor["id"]
    assert client.put(
        f"/api/clinical-notes/{note_id}",
        headers=headers,
        json={"soap_content": corrected},
    ).status_code == 409

    transcript_update = client.put(
        f"/api/transcripts/{transcript_id}",
        headers=headers,
        json={"corrected_text": "Patient reports a mild headache. No fever."},
    )
    assert transcript_update.status_code == 200
    stale = client.get(result_url, headers=headers)
    assert stale.status_code == 200
    assert stale.json()["is_outdated"] is True
    assert client.get(f"/api/clinical-notes/{note_id}/pdf", headers=headers).status_code == 409
    assert client.post(generate_url, headers=headers).status_code == 409

    refreshed_extraction = client.post(
        f"/api/consultations/{consultation_id}/extract-medical-info",
        headers=headers,
    )
    assert refreshed_extraction.status_code == 202
    regenerated = client.post(generate_url, headers=headers)
    assert regenerated.status_code == 202
    assert regenerated.json()["id"] != note_id
    history = client.get(
        f"/api/clinical-notes?consultation_id={consultation_id}&limit=100",
        headers=headers,
    )
    assert history.status_code == 200
    assert {item["id"] for item in history.json()} >= {note_id, regenerated.json()["id"]}


def test_ai_prescription_draft_review_approval_pdf_and_authorization(test_context, monkeypatch):
    client, session_factory = test_context
    doctor, headers = _register_and_login(client, "Dr. Rx", "rx@example.com")
    _, other_headers = _register_and_login(client, "Dr. Other Rx", "other-rx@example.com")
    patient = client.post(
        "/api/patients",
        headers=headers,
        json={
            "full_name": "Prescription Patient",
            "date_of_birth": "1985-03-10",
            "gender": "Female",
            "phone": "555-1000",
        },
    ).json()
    consultation = client.post(
        "/api/consultations",
        headers=headers,
        json={
            "patient_id": patient["id"],
            "doctor_id": doctor["id"],
            "chief_complaint": "Prescription drafting",
        },
    ).json()
    consultation_id = consultation["id"]
    transcript = client.post(
        "/api/transcripts",
        headers=headers,
        json={
            "consultation_id": consultation_id,
            "transcript_text": "Doctor: I will prescribe amoxicillin 500 mg orally twice daily for seven days.",
            "transcription_status": "completed",
        },
    )
    assert transcript.status_code == 201

    generated = PrescriptionGenerationContent.model_validate(
        {
            "patient_id": patient["id"],
            "consultation_id": consultation_id,
            "medications": [
                {
                    "medication_name": "amoxicillin",
                    "strength": "500 mg",
                    "dosage": "500 mg",
                    "route": "Oral",
                    "frequency": "twice daily",
                    "duration": "7 days",
                    "quantity": None,
                    "instructions": "Take as directed.",
                    "source_text": "Doctor: I will prescribe amoxicillin 500 mg orally twice daily for seven days.",
                    "missing_fields": ["Missing quantity"],
                    "confidence": 0.95,
                }
            ],
            "additional_instructions": ["Review quantity if needed."],
            "follow_up": [],
            "requires_doctor_review": True,
        }
    )
    monkeypatch.setattr(
        "app.services.prescription_service.generate_prescription_content",
        lambda _text, _extraction, _soap, _consultation_id, _patient_id: generated,
    )
    generate_url = f"/api/consultations/{consultation_id}/generate-prescription"
    assert client.post(generate_url, headers=other_headers).status_code == 403
    queued = client.post(generate_url, headers=headers)
    assert queued.status_code == 202, queued.text
    queued_data = queued.json()
    prescription_id = queued_data["id"]
    assert queued_data["status"] == "draft"
    queued_data = client.get(
        f"/api/prescriptions/{prescription_id}",
        headers=headers,
    ).json()
    assert queued_data["generation_status"] == "completed"
    assert queued_data["original_ai_data"]["medications"][0]["dosage"] == "500 mg", queued_data
    assert queued_data["items"][0]["missing_fields"] == ["Missing quantity"]

    assert client.post(
        f"/api/prescriptions/{prescription_id}/approve",
        headers=headers,
    ).status_code == 409

    under_review = client.post(
        f"/api/prescriptions/{prescription_id}/review",
        headers=headers,
    )
    assert under_review.status_code == 200
    assert under_review.json()["status"] == "under_review"

    item_id = under_review.json()["items"][0]["id"]
    corrected = client.put(
        f"/api/prescriptions/{prescription_id}/items/{item_id}",
        headers=headers,
        json={
            "quantity": "14 capsules",
            "missing_fields": [],
        },
    )
    assert corrected.status_code == 200
    approved = client.post(
        f"/api/prescriptions/{prescription_id}/approve",
        headers=headers,
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["status"] == "approved"
    assert approved.json()["approved_by_user_id"] == doctor["id"]
    assert approved.json()["corrected_data"] is not None

    pdf = client.get(
        f"/api/prescriptions/{prescription_id}/pdf",
        headers=headers,
    )
    assert pdf.status_code == 200
    assert pdf.headers["content-type"] == "application/pdf"
    assert pdf.content.startswith(b"%PDF")
    audit_db = session_factory()
    assert audit_db.query(AuditLog).filter_by(
        action="PRESCRIPTION_PDF_DOWNLOADED",
        entity_id=prescription_id,
        user_id=doctor["id"],
    ).count() == 1
    audit_db.close()
    assert client.get(
        f"/api/prescriptions/{prescription_id}/pdf",
        headers=other_headers,
    ).status_code == 403


def test_empty_ai_prescription_requires_doctor_entered_explicit_order(test_context, monkeypatch):
    client, _ = test_context
    doctor, headers = _register_and_login(client, "Dr. Empty Rx", "empty-rx@example.com")
    patient = client.post(
        "/api/patients",
        headers=headers,
        json={
            "full_name": "No Order Patient",
            "date_of_birth": "1991-04-12",
            "gender": "Other",
            "phone": "555-1100",
        },
    ).json()
    consultation = client.post(
        "/api/consultations",
        headers=headers,
        json={
            "patient_id": patient["id"],
            "doctor_id": doctor["id"],
            "chief_complaint": "No explicit medication order",
        },
    ).json()
    consultation_id = consultation["id"]
    client.post(
        "/api/transcripts",
        headers=headers,
        json={
            "consultation_id": consultation_id,
            "transcript_text": "Doctor and patient discussed symptoms; no medication order was given.",
            "transcription_status": "completed",
        },
    )
    generated = PrescriptionGenerationContent.model_validate(
        {
            "patient_id": patient["id"],
            "consultation_id": consultation_id,
            "medications": [],
            "requires_doctor_review": True,
        }
    )
    monkeypatch.setattr(
        "app.services.prescription_service.generate_prescription_content",
        lambda _text, _extraction, _soap, _consultation_id, _patient_id: generated,
    )
    result = client.post(
        f"/api/consultations/{consultation_id}/generate-prescription",
        headers=headers,
    )
    assert result.status_code == 202
    prescription_id = result.json()["id"]
    generated_result = client.get(
        f"/api/prescriptions/{prescription_id}",
        headers=headers,
    )
    assert generated_result.json()["generation_status"] == "completed"
    assert generated_result.json()["original_ai_data"]["medications"] == []
    blocked = client.post(
        f"/api/prescriptions/{prescription_id}/approve",
        headers=headers,
    )
    assert blocked.status_code == 409
    assert "under review" in blocked.json()["detail"]

    assert client.post(
        f"/api/prescriptions/{prescription_id}/review",
        headers=headers,
    ).status_code == 200
    blocked = client.post(
        f"/api/prescriptions/{prescription_id}/approve",
        headers=headers,
    )
    assert blocked.status_code == 409
    assert "No medication orders are present" in blocked.json()["detail"]
    added = client.post(
        f"/api/prescriptions/{prescription_id}/items",
        headers=headers,
        json={
            "medicine_name": "Doctor-entered medication",
            "dosage": "1 tablet",
            "route": "Oral",
            "frequency": "Once daily",
            "duration": "5 days",
            "quantity": "5 tablets",
            "source_text": "Entered directly by doctor",
        },
    )
    assert added.status_code == 201
    approved = client.post(
        f"/api/prescriptions/{prescription_id}/approve",
        headers=headers,
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["status"] == "approved"
    assert approved.json()["original_ai_data"]["medications"] == []
    assert approved.json()["corrected_data"]["items"][0]["medicine_name"] == (
        "Doctor-entered medication"
    )


def test_prescription_generation_deduplicates_and_transcript_edits_invalidate(test_context, monkeypatch):
    client, _ = test_context
    doctor, headers = _register_and_login(client, "Dr. Freshness", "freshness@example.com")
    patient = client.post(
        "/api/patients",
        headers=headers,
        json={
            "full_name": "Source Patient",
            "date_of_birth": "1990-04-12",
            "gender": "Female",
            "phone": "555-2000",
        },
    ).json()
    consultation = client.post(
        "/api/consultations",
        headers=headers,
        json={
            "patient_id": patient["id"],
            "doctor_id": doctor["id"],
            "chief_complaint": "Prescription source freshness",
        },
    ).json()
    transcript = client.post(
        "/api/transcripts",
        headers=headers,
        json={
            "consultation_id": consultation["id"],
            "transcript_text": "The doctor explicitly ordered a medicine.",
            "transcription_status": "completed",
        },
    ).json()
    monkeypatch.setattr("app.routes.prescriptions.process_prescription_generation", lambda _id: None)

    generate_url = f"/api/consultations/{consultation['id']}/generate-prescription"
    first = client.post(generate_url, headers=headers)
    duplicate = client.post(generate_url, headers=headers)
    assert first.status_code == duplicate.status_code == 202
    assert first.json()["id"] == duplicate.json()["id"]
    assert first.json()["generation_status"] == "pending"

    extraction_data = MedicalExtractionData.model_validate(
        {"chief_complaint": {"value": "Headache", "source": "Patient-reported"}}
    )
    monkeypatch.setattr(
        "app.services.medical_extraction_service.extract_medical_information",
        lambda _text: extraction_data,
    )
    extraction = client.post(
        f"/api/consultations/{consultation['id']}/extract-medical-info",
        headers=headers,
    )
    assert extraction.status_code == 202
    assert client.get(
        f"/api/prescriptions/{first.json()['id']}",
        headers=headers,
    ).json()["is_outdated"] is True

    second = client.post(generate_url, headers=headers)
    assert second.status_code == 202
    second_id = second.json()["id"]
    assert second_id != first.json()["id"]
    soap_content = SoapNoteContent.model_validate(
        {
            "subjective": {"chief_complaint": "Headache"},
            "objective": {},
            "assessment": {"clinical_impression": "No diagnosis documented."},
            "plan": {},
            "review_required": True,
        }
    )
    monkeypatch.setattr(
        "app.services.soap_note_service.generate_soap_content",
        lambda _text, _extraction: soap_content,
    )
    soap = client.post(
        f"/api/consultations/{consultation['id']}/generate-soap",
        headers=headers,
    )
    assert soap.status_code == 202
    assert client.get(
        f"/api/prescriptions/{second_id}",
        headers=headers,
    ).json()["is_outdated"] is True

    updated = client.put(
        f"/api/transcripts/{transcript['id']}",
        headers=headers,
        json={"corrected_text": "The doctor explicitly ordered a different medicine."},
    )
    assert updated.status_code == 200
    prescription = client.get(f"/api/prescriptions/{first.json()['id']}", headers=headers)
    assert prescription.status_code == 200
    assert prescription.json()["is_outdated"] is True


def test_patient_access_is_owner_or_treating_doctor_and_admin_can_reassign(test_context):
    client, session_factory = test_context
    owner, owner_headers = _register_and_login(client, "Dr. Owner", "owner@example.com")
    other, other_headers = _register_and_login(client, "Dr. Other", "other@example.com")
    patient = client.post(
        "/api/patients",
        headers=owner_headers,
        json={
            "full_name": "Private Patient",
            "date_of_birth": "1988-06-01",
            "gender": "Female",
            "phone": "555-3333",
        },
    ).json()
    patient_id = patient["id"]
    assert patient["owner_user_id"] == owner["id"]
    assert client.get("/api/patients", headers=other_headers).json()["total"] == 0
    assert client.get(f"/api/patients/{patient_id}", headers=other_headers).status_code == 403
    assert client.put(
        f"/api/patients/{patient_id}",
        headers=other_headers,
        json={"full_name": "Unauthorized Change"},
    ).status_code == 403
    assert client.delete(f"/api/patients/{patient_id}", headers=other_headers).status_code == 403
    owner_consultation = client.post(
        "/api/consultations",
        headers=owner_headers,
        json={
            "patient_id": patient_id,
            "doctor_id": owner["id"],
            "chief_complaint": "Owner's consultation",
        },
    )
    assert owner_consultation.status_code == 201
    assert client.get(f"/api/patients/{patient_id}", headers=other_headers).status_code == 403

    admin_db = session_factory()
    admin = User(
        full_name="Patient Admin",
        email="patient-admin@example.com",
        hashed_password=hash_password("AdminPass123!"),
        role=UserRole.ADMIN,
        is_active=True,
    )
    admin_db.add(admin)
    admin_db.commit()
    admin_db.close()
    admin_login = client.post(
        "/api/auth/login",
        json={"email": "patient-admin@example.com", "password": "AdminPass123!"},
    )
    admin_headers = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}
    reassigned = client.put(
        f"/api/patients/{patient_id}",
        headers=admin_headers,
        json={"owner_user_id": other["id"]},
    )
    assert reassigned.status_code == 200
    assert reassigned.json()["owner_user_id"] == other["id"]
    assert client.get(f"/api/patients/{patient_id}", headers=other_headers).status_code == 200

    consultation = client.post(
        "/api/consultations",
        headers=other_headers,
        json={
            "patient_id": patient_id,
            "doctor_id": other["id"],
            "chief_complaint": "Historical access",
        },
    )
    assert consultation.status_code == 201
    assert client.get(f"/api/patients/{patient_id}", headers=owner_headers).status_code == 200


def test_invalid_request_validation(test_context):
    client, _ = test_context
    _, headers = _register_and_login(client, "Dr. Validate", "validate@example.com")

    # Missing required patient fields returns 422
    bad_patient = client.post("/api/patients", headers=headers, json={"full_name": ""})
    assert bad_patient.status_code == 422

    # Short password rejected on registration
    bad_reg = client.post(
        "/api/auth/register",
        json={"full_name": "Short Pw", "email": "short@example.com", "password": "123"},
    )
    assert bad_reg.status_code == 422
