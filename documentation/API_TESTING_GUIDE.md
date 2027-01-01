# API Testing Guide & Test Cases

**Project:** AI-Powered Doctor's Note Taker & Prescription System  
**Scope:** Backend REST APIs, audio recordings, and Gemini transcription
**Base URL:** `http://127.0.0.1:8000`  
**Swagger UI:** `http://127.0.0.1:8000/docs`  

---

## 1. Prerequisites & Server Startup

1. Ensure PostgreSQL is running and migrations are applied (`alembic upgrade head`).
2. Start the FastAPI backend:
   ```powershell
   cd f:\doctor-ai-system\backend
   .\venv\Scripts\Activate.ps1
   uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
   ```
3. Run the automated pytest suite anytime:
   ```powershell
   cd f:\doctor-ai-system\backend
   .\venv\Scripts\pytest.exe -v
   ```
   > Automated tests use an isolated in-memory SQLite database and never modify PostgreSQL data.

---

## 2. How to Authenticate in Swagger UI (`/docs`)

1. Run **TC-AUTH-01** (`POST /api/auth/register`) to create a doctor account.
2. Click the green **Authorize** button at the top-right of `/docs`.
3. In the `username` field, enter your **email** (e.g., `dr.one@example.com`).
4. In the `password` field, enter your **password** (e.g., `StrongPass123!`).
5. Click **Authorize → Close**.
6. All protected endpoints will now automatically send `Authorization: Bearer <token>`.

---

## 3. Health Check Test Cases

| ID | Method & Endpoint | Auth | Expected Status | Expected Result |
|---|---|---|---|---|
| **TC-HLTH-01** | `GET /api/health` | No | `200 OK` | `{"status": "healthy", "project": "AI-Powered Doctor's Note Taker & Prescription System"}` |
| **TC-HLTH-02** | `GET /api/health/db` | No | `200 OK` | `{"status": "healthy", "database": "connected"}` |

---

## 4. Authentication & Authorization Test Cases

### TC-AUTH-01: Register Doctor A (Valid)
- **Endpoint:** `POST /api/auth/register`
- **Auth:** No
- **Body:**
  ```json
  {
    "full_name": "Dr. One",
    "email": "dr.one@example.com",
    "password": "StrongPass123!"
  }
  ```
- **Expected Status:** `201 Created`
- **Verify:**
  - `role` is `"doctor"` (never `"admin"`).
  - `hashed_password` is **NOT** present in the response.
  - Save returned `id` as `DOCTOR_1_ID`.

### TC-AUTH-02: Register Duplicate Email (Negative)
- **Endpoint:** `POST /api/auth/register`
- **Body:** Same as TC-AUTH-01
- **Expected Status:** `409 Conflict`
- **Verify:** Error detail mentions account with this email already exists.

### TC-AUTH-03: Register Short Password (Validation)
- **Endpoint:** `POST /api/auth/register`
- **Body:**
  ```json
  {
    "full_name": "Short Pass",
    "email": "short@example.com",
    "password": "123"
  }
  ```
- **Expected Status:** `422 Unprocessable Entity`

### TC-AUTH-04: Register Doctor B (For IDOR / Isolation Tests)
- **Endpoint:** `POST /api/auth/register`
- **Body:**
  ```json
  {
    "full_name": "Dr. Two",
    "email": "dr.two@example.com",
    "password": "StrongPass123!"
  }
  ```
- **Expected Status:** `201 Created`
- **Verify:** Save returned `id` as `DOCTOR_2_ID`.

### TC-AUTH-05: Login (Valid JSON)
- **Endpoint:** `POST /api/auth/login`
- **Body:**
  ```json
  {
    "email": "dr.one@example.com",
    "password": "StrongPass123!"
  }
  ```
- **Expected Status:** `200 OK`
- **Verify:** Returns `access_token`, `token_type: "bearer"`, `expires_in_minutes`, and `user`. Save token as `TOKEN_1`.

### TC-AUTH-06: Login (Wrong Password)
- **Endpoint:** `POST /api/auth/login`
- **Body:**
  ```json
  {
    "email": "dr.one@example.com",
    "password": "WrongPassword!"
  }
  ```
- **Expected Status:** `401 Unauthorized`

### TC-AUTH-07: Access Protected Route Without Token
- **Endpoint:** `GET /api/patients` (and `GET /api/auth/me`, `GET /api/dashboard/summary`)
- **Auth:** None
- **Expected Status:** `401 Unauthorized`

### TC-AUTH-08: Get Current User
- **Endpoint:** `GET /api/auth/me`
- **Auth:** `TOKEN_1`
- **Expected Status:** `200 OK`
- **Verify:** Returns `dr.one@example.com` without `hashed_password`.

### TC-AUTH-09: Logout
- **Endpoint:** `POST /api/auth/logout`
- **Auth:** `TOKEN_1`
- **Expected Status:** `200 OK`
- **Verify:** Returns logout message instructing client to discard token; writes `USER_LOGOUT` to `audit_logs`.

### TC-AUTH-10: Doctor Accessing Admin-Only Users Endpoint (RBAC)
- **Endpoint:** `GET /api/users`
- **Auth:** `TOKEN_1` (doctor role)
- **Expected Status:** `403 Forbidden`

> **Optional Admin Test:** To test `GET /api/users`, `GET /api/users/{id}`, and `PUT /api/users/{id}` as admin, promote a user locally in PostgreSQL:
> ```sql
> UPDATE users SET role = 'admin' WHERE email = 'admin@example.com';
> ```
> Then log in again to get an admin token and expect `200 OK`.

---

## 5. Patient Management Test Cases

*(Use `TOKEN_1` for all requests unless noted.)*

### TC-PAT-01: Create Patient (Valid)
- **Endpoint:** `POST /api/patients`
- **Body:**
  ```json
  {
    "full_name": "Jane Demo",
    "date_of_birth": "1990-05-14",
    "gender": "Female",
    "phone": "555-0100",
    "email": "jane.demo@example.com",
    "address": "123 Demo Street",
    "allergies": "Penicillin",
    "medical_history": "None reported"
  }
  ```
- **Expected Status:** `201 Created`
- **Verify:** Save returned `id` as `PATIENT_ID`.

### TC-PAT-02: Create Patient (Missing Required Fields)
- **Endpoint:** `POST /api/patients`
- **Body:**
  ```json
  {
    "full_name": ""
  }
  ```
- **Expected Status:** `422 Unprocessable Entity`

### TC-PAT-03: List Patients with Search & Pagination
- **Endpoint:** `GET /api/patients?search=Jane&skip=0&limit=10`
- **Expected Status:** `200 OK`
- **Verify:** Response contains `items`, `total` (`>= 1`), `skip`, `limit`.

### TC-PAT-04: Get Patient by ID
- **Endpoint:** `GET /api/patients/{PATIENT_ID}`
- **Expected Status:** `200 OK`

### TC-PAT-05: Get Non-Existent Patient
- **Endpoint:** `GET /api/patients/999999`
- **Expected Status:** `404 Not Found`

### TC-PAT-06: Update Patient
- **Endpoint:** `PUT /api/patients/{PATIENT_ID}`
- **Body:**
  ```json
  {
    "phone": "555-0199",
    "allergies": "Penicillin, Sulfa drugs"
  }
  ```
- **Expected Status:** `200 OK`
- **Verify:** `phone` and `allergies` are updated.

### TC-PAT-07: Safe Delete — Unlinked Patient
1. Create a temporary patient via `POST /api/patients` (save as `TEMP_PATIENT_ID`).
2. Call `DELETE /api/patients/{TEMP_PATIENT_ID}`.
- **Expected Status:** `200 OK`

### TC-PAT-08: Safe Delete — Patient With Linked Consultation (Blocked)
*(Run this after **TC-CON-01**.)*
- **Endpoint:** `DELETE /api/patients/{PATIENT_ID}`
- **Expected Status:** `409 Conflict`
- **Verify:** Record is **not** deleted; linked medical history is preserved.

### TC-PAT-09: Patient Ownership and Administrative Reassignment
- Create a patient as Doctor A and verify `owner_user_id` is Doctor A.
- Doctor B must receive `403 Forbidden` for list/get/update/delete until they are assigned the patient or have an existing consultation for them.
- An administrator can reassign with `PUT /api/patients/{PATIENT_ID}` and `{"owner_user_id": DOCTOR_2_ID}`. Only a doctor account may be assigned as owner.
- A doctor who already has a consultation retains patient access after reassignment. Ambiguous legacy patients remain ownerless until an administrator assigns an owner.

---

## 6. Consultation Test Cases

### TC-CON-01: Create Consultation (Doctor A)
- **Endpoint:** `POST /api/consultations`
- **Auth:** `TOKEN_1`
- **Body:**
  ```json
  {
    "patient_id": 1,
    "doctor_id": 1,
    "chief_complaint": "Persistent dry cough for 5 days"
  }
  ```
  *(Replace `patient_id` with `PATIENT_ID` and `doctor_id` with `DOCTOR_1_ID`.)*
- **Expected Status:** `201 Created`
- **Verify:** Initial `status` is `"created"`. Save returned `id` as `CONSULTATION_ID`.

### TC-CON-02: Create Consultation with Non-Existent Patient
- **Endpoint:** `POST /api/consultations`
- **Auth:** `TOKEN_1`
- **Body:**
  ```json
  {
    "patient_id": 999999,
    "doctor_id": 1,
    "chief_complaint": "Test"
  }
  ```
- **Expected Status:** `404 Not Found`

### TC-CON-03: List Consultations with Filters
- **Endpoint:** `GET /api/consultations?patient_id={PATIENT_ID}&status=created&skip=0&limit=10`
- **Auth:** `TOKEN_1`
- **Expected Status:** `200 OK`
- **Verify:** Contains `CONSULTATION_ID`.

### TC-CON-04: IDOR Check — Doctor B Cannot Access Doctor A's Consultation
- **Endpoint:** `GET /api/consultations/{CONSULTATION_ID}`
- **Auth:** `TOKEN_2` (log in as `dr.two@example.com`)
- **Expected Status:** `403 Forbidden`

### TC-CON-05: Update Consultation Details
- **Endpoint:** `PUT /api/consultations/{CONSULTATION_ID}`
- **Auth:** `TOKEN_1`
- **Body:**
  ```json
  {
    "chief_complaint": "Persistent dry cough and mild fatigue"
  }
  ```
- **Expected Status:** `200 OK`

### TC-CON-06: Valid Status Transitions (`created` → `in_progress` → `completed`)
1. `PATCH /api/consultations/{CONSULTATION_ID}/status` with `{"status": "in_progress"}` → **`200 OK`**
2. `PATCH /api/consultations/{CONSULTATION_ID}/status` with `{"status": "completed"}` → **`200 OK`**

### TC-CON-07: Invalid Backward Status Transition (`completed` → `created`)
- **Endpoint:** `PATCH /api/consultations/{CONSULTATION_ID}/status`
- **Auth:** `TOKEN_1`
- **Body:** `{"status": "created"}`
- **Expected Status:** `400 Bad Request`

---

## 7. Clinical Notes (SOAP) Test Cases

### TC-NOTE-01: Create Clinical Note Draft
- **Endpoint:** `POST /api/clinical-notes`
- **Auth:** `TOKEN_1`
- **Body:**
  ```json
  {
    "consultation_id": 1,
    "doctor_id": 1,
    "subjective": "Patient reports cough for 5 days.",
    "objective": "Vitals stable; lungs clear.",
    "assessment": "Mild upper respiratory irritation (draft).",
    "plan": "Rest and hydration (draft)."
  }
  ```
- **Expected Status:** `201 Created`
- **Verify:** `status` is `"draft"` and `approved_at` is `null`. Save `id` as `NOTE_ID`.

### TC-NOTE-02: Update Draft Note
- **Endpoint:** `PUT /api/clinical-notes/{NOTE_ID}`
- **Auth:** `TOKEN_1`
- **Body:**
  ```json
  {
    "plan": "Rest, hydration, and follow up in 7 days if symptoms persist."
  }
  ```
- **Expected Status:** `200 OK`
- **Verify:** Passing `"status": "approved"` inside `PUT` does **not** approve the note (must use `/approve`).

### TC-NOTE-03: IDOR Check — Doctor B Cannot Approve Doctor A's Note
- **Endpoint:** `POST /api/clinical-notes/{NOTE_ID}/approve`
- **Auth:** `TOKEN_2`
- **Expected Status:** `403 Forbidden`

### TC-NOTE-04: Approve Note (Doctor A)
- **Endpoint:** `POST /api/clinical-notes/{NOTE_ID}/approve`
- **Auth:** `TOKEN_1`
- **Expected Status:** `200 OK`
- **Verify:** `status` is `"approved"` and `approved_at` is populated (UTC timestamp).

### TC-NOTE-05: Immutability Check — Cannot Overwrite Approved Note
- **Endpoint:** `PUT /api/clinical-notes/{NOTE_ID}`
- **Auth:** `TOKEN_1`
- **Body:** `{"plan": "Unauthorized overwrite attempt"}`
- **Expected Status:** `409 Conflict`

### TC-NOTE-06: Cannot Re-Approve Already Approved Note
- **Endpoint:** `POST /api/clinical-notes/{NOTE_ID}/approve`
- **Auth:** `TOKEN_1`
- **Expected Status:** `409 Conflict`

---

## 8. Prescription & Prescription Item Test Cases

### TC-RX-01: Create Prescription Draft with Items
- **Endpoint:** `POST /api/prescriptions`
- **Auth:** `TOKEN_1`
- **Body:**
  ```json
  {
    "consultation_id": 1,
    "doctor_id": 1,
    "patient_id": 1,
    "instructions": "Demo prescription draft — review before approving.",
    "items": [
      {
        "medicine_name": "Cetirizine",
        "strength": "10mg",
        "dosage": "1 tablet",
        "frequency": "Once daily",
        "duration": "5 days",
        "route": "Oral",
        "quantity": "5 tablets",
        "additional_instructions": "Take at bedtime"
      }
    ]
  }
  ```
- **Expected Status:** `201 Created`
- **Verify:** `status` is `"draft"`, `approved_at` is `null`, `items` length is `1`. Save `id` as `RX_ID`.

### TC-RX-02: Mismatched Patient ID Rejected
- **Endpoint:** `POST /api/prescriptions`
- **Auth:** `TOKEN_1`
- **Body:** Same as TC-RX-01 but with a `patient_id` that does not belong to `consultation_id`.
- **Expected Status:** `400 Bad Request`

### TC-RX-03: Add Medication Item to Draft Prescription
- **Endpoint:** `POST /api/prescriptions/{RX_ID}/items`
- **Auth:** `TOKEN_1`
- **Body:**
  ```json
  {
    "medicine_name": "Saline Nasal Spray",
    "strength": "0.9%",
    "dosage": "2 sprays",
    "frequency": "Twice daily",
    "duration": "7 days",
    "route": "Intranasal"
  }
  ```
- **Expected Status:** `201 Created`
- **Verify:** Save returned `id` as `ITEM_ID`.

### TC-RX-04: Update Medication Item in Draft Prescription
- **Endpoint:** `PUT /api/prescriptions/{RX_ID}/items/{ITEM_ID}`
- **Auth:** `TOKEN_1`
- **Body:** `{"duration": "10 days"}`
- **Expected Status:** `200 OK`

### TC-RX-05: Approve Prescription
- **Endpoint:** `POST /api/prescriptions/{RX_ID}/approve`
- **Auth:** `TOKEN_1`
- **Expected Status:** `200 OK`
- **Verify:** `status` is `"approved"` and `approved_at` is set.

### TC-RX-06: Immutability Check — Cannot Edit Approved Prescription or Items
- `PUT /api/prescriptions/{RX_ID}` with `{"instructions": "Overwrite"}` → **`409 Conflict`**
- `POST /api/prescriptions/{RX_ID}/items` → **`409 Conflict`**
- `PUT /api/prescriptions/{RX_ID}/items/{ITEM_ID}` → **`409 Conflict`**

### TC-RX-07: Cancel Prescription (Preserves Record)
- **Endpoint:** `POST /api/prescriptions/{RX_ID}/cancel`
- **Auth:** `TOKEN_1`
- **Expected Status:** `200 OK`
- **Verify:** `status` is `"cancelled"`; calling `GET /api/prescriptions/{RX_ID}` still returns the record.

---

## 9. Audio Recordings & Transcript Test Cases

### TC-REC-01: Upload Audio to an Authorized Consultation
- **Endpoint:** `POST /api/recordings/upload`
- **Auth:** `TOKEN_1`
- **Body type:** `multipart/form-data`
- **Fields:** `consultation_id` (an authorized consultation ID), `file` (WAV, MP3, M4A, or WebM), and optional `duration_seconds`.
- **Expected Status:** `201 Created`
- **Verify:** Save returned `id` as `RECORDING_ID`; response includes detected `mime_type` and does not expose a storage path.

### TC-REC-02: Reject Invalid Audio
- Try an unsupported extension, supported extension with mismatched bytes, and an empty file.
- **Expected Status:** `415 Unsupported Media Type` for unsupported/mismatched content; `400 Bad Request` for empty files.

### TC-REC-03: IDOR Check — Doctor B Cannot Access Recording
- Try `GET /api/recordings/{RECORDING_ID}` and `GET /api/recordings/{RECORDING_ID}/audio` using `TOKEN_2`.
- **Expected Status:** `403 Forbidden`

### TC-REC-04: List and Play Authorized Audio
- **Endpoints:** `GET /api/recordings?consultation_id={CONSULTATION_ID}` and `GET /api/recordings/{RECORDING_ID}/audio`
- **Auth:** `TOKEN_1`
- **Expected Status:** `200 OK`; playback returns the detected media type and is private/no-store.

### TC-REC-05: Remove Audio
- **Endpoint:** `DELETE /api/recordings/{RECORDING_ID}`
- **Auth:** `TOKEN_1`
- **Default behavior:** Archives the recording and retains its private file. `RECORDINGS_DELETE_MODE=delete` permanently deletes the file and metadata; failed file deletion remains pending and can be retried.
- **Verify:** Removed recordings no longer appear in lists or play.

Audio storage defaults to `backend/storage/recordings` and is configurable with `RECORDINGS_STORAGE_DIR`. The backend upload limit defaults to 50 MiB (`MAX_AUDIO_UPLOAD_BYTES=52428800`); match the frontend limit with `VITE_MAX_AUDIO_UPLOAD_MB=50`. Apply the MIME metadata migration with `alembic upgrade head`.

### TC-TR-01: Store Transcript Metadata/Text
- **Endpoint:** `POST /api/transcripts`
- **Auth:** `TOKEN_1`
- **Body:**
  ```json
  {
    "consultation_id": 1,
    "recording_id": 1,
    "transcript_text": "Placeholder transcript text for API testing.",
    "language": "en",
    "transcription_status": "completed"
  }
  ```
- **Expected Status:** `201 Created`
- **Verify:** Save returned `id` as `TRANSCRIPT_ID`.

### TC-TR-02: IDOR Check — Doctor B Cannot Access Transcript
- **Endpoint:** `GET /api/transcripts/{TRANSCRIPT_ID}`
- **Auth:** `TOKEN_2`
- **Expected Status:** `403 Forbidden`

### TC-GEM-01: Queue Gemini Transcription
- Configure `GEMINI_API_KEY` in `backend/.env`, apply `alembic upgrade head`, and upload a non-sensitive test recording to an authorized consultation.
- **Endpoint:** `POST /api/recordings/{RECORDING_ID}/transcribe`
- **Auth:** `TOKEN_1`
- **Expected Status:** `202 Accepted`; response begins with `transcription_status: "pending"`.
- **Verify:** Poll `GET /api/recordings/{RECORDING_ID}/transcription` until `completed` or `failed`. The result contains original `transcript_text`, status, and no filesystem path.
- The job sends the actual recording to Google Gemini. The API returns a safe failure if the server key is missing, the model is unavailable, or the request fails.

### TC-GEM-02: Retry and Duplicate Prevention
- A second `POST /api/recordings/{RECORDING_ID}/transcribe` does not create a duplicate job. A failed job can be explicitly retried with `POST /api/recordings/{RECORDING_ID}/transcribe/retry`.
- **Verify:** Retry is available only for failed jobs; unauthorized doctors receive `403 Forbidden`.

### TC-GEM-03: Correct a Transcript Without Overwriting the Original
- **Endpoint:** `PUT /api/transcripts/{TRANSCRIPT_ID}`
- **Auth:** `TOKEN_1`
- **Body:** `{"corrected_text": "Doctor-corrected text"}`
- **Expected Status:** `200 OK`
- **Verify:** `transcript_text` remains the generated original and the edit appears in `corrected_text`. An unauthorized doctor receives `403 Forbidden`.

The Gemini key and model are backend-only settings (`GEMINI_API_KEY`, `GEMINI_MODEL`; default model `gemini-helium`). `GEMINI_REQUEST_TIMEOUT_MS` defaults to 300000. This feature uploads audio to Google Gemini; verify institutional approval, patient notice/consent, vendor data-processing terms, retention, and applicable requirements before using real patient data. The user interface's confirmation does not establish compliance. For current model availability, quotas, and pricing, see Google's [audio](https://ai.google.dev/gemini-api/docs/audio), [models](https://ai.google.dev/gemini-api/docs/models), [rate limits](https://ai.google.dev/gemini-api/docs/rate-limits), and [pricing](https://ai.google.dev/gemini-api/docs/pricing) documentation.

## 10. Medical Information Extraction Test Cases

Apply migrations with `alembic upgrade head`, configure the existing backend Gemini settings, and save a completed transcript before trying extraction. Test with synthetic or non-sensitive consultation text unless all applicable patient-data processing approvals are in place.

### TC-ME-01: Extract Structured Information
- **Endpoint:** `POST /api/consultations/{CONSULTATION_ID}/extract-medical-info`
- **Auth:** `TOKEN_1`
- **Expected Status:** `202 Accepted`
- **Verify:** Poll `GET /api/consultations/{CONSULTATION_ID}/medical-extraction` until completed or failed. A completed result is Pydantic-validated, persisted, and linked to the source transcript ID and text snapshot.
- Try explicit negation (for example, a patient denies fever), an allergy, a medication without dosage, and unclear or contradictory statements. Verify negation/status and uncertainty are preserved and missing values remain null or empty.

### TC-ME-02: Missing Transcript, Empty Transcript, and Gemini Failure
- Without a completed transcript, extraction returns `409 Conflict`. Empty saved text returns `422 Unprocessable Entity`.
- With no configured Gemini key or an unavailable model, the job ends in `failed` with a safe error and no fabricated extraction.
- Invalid JSON or schema fields from Gemini fail validation rather than being saved as a successful result.

### TC-ME-03: Doctor Authorization
- Doctor B calling the extraction POST, GET, or correction endpoint for Doctor A's consultation returns `403 Forbidden`.

### TC-ME-04: Correct and Preserve AI Extraction
- **Endpoint:** `PUT /api/medical-extractions/{EXTRACTION_ID}`
- **Body:** `{"corrected_data": { ...validated structured fields... }}`
- **Verify:** The response includes unchanged `extracted_data` and the saved `corrected_data`; the correction is audit-logged.

### TC-ME-05: Transcript Version Invalidation
- Edit the transcript using `PUT /api/transcripts/{TRANSCRIPT_ID}` after extraction.
- **Verify:** `GET /api/consultations/{CONSULTATION_ID}/medical-extraction` reports `is_outdated: true`; corrections to that stale extraction are rejected. Re-extracting uses the latest corrected transcript and preserves the prior extraction record.

Extraction uses the configured Step 6 Gemini model and the `medical_extractions` JSONB table. The automated suite runs against isolated SQLite; it does not demonstrate a live Gemini request or modify PostgreSQL.

---

## 11. SOAP Note Generation and Review Test Cases

Apply the latest Alembic migrations and use synthetic/non-sensitive transcript data. A completed transcript and completed current extraction are required. SOAP generation uses the configured Gemini model, and the consultation page requires confirmation of applicable processing approvals.

### TC-SOAP-01: Generate and Retrieve a Draft
- **Endpoint:** `POST /api/consultations/{CONSULTATION_ID}/generate-soap`
- **Auth:** `TOKEN_1`
- **Expected Status:** `202 Accepted`
- **Verify:** Poll `GET /api/consultations/{CONSULTATION_ID}/soap-note`; check status, model name, transcript/extraction IDs, and source snapshots. Missing or stale source data must be rejected.

### TC-SOAP-02: Retry Failure and Prevent Duplicate Jobs
- With Gemini unavailable, verify generation becomes `failed` with a safe error and no fabricated content. Retry with `POST /api/soap-notes/{NOTE_ID}/regenerate`. A duplicate request for a current pending/processing note must not start another job.

### TC-SOAP-03: Edit, Preserve Original, and Approve
- **Endpoint:** `PUT /api/clinical-notes/{NOTE_ID}`
- Save `{"soap_content": { ...validated SOAP object... }, "review_status": "draft"}` and verify `generated_soap` remains unchanged while `corrected_soap` is stored separately.
- Set `{"review_status":"under_review"}`, then approve with `POST /api/clinical-notes/{NOTE_ID}/approve`. Approval before review, after source changes, or by another doctor must be rejected. Approved notes are immutable.

### TC-SOAP-04: Source Version Changes and Regeneration
- Edit the transcript or medical extraction and verify the SOAP note becomes outdated. Editing, approval, and export of stale content must fail. Generate a new version and verify the older row remains available in note history.

### TC-SOAP-05: PDF Export
- **Endpoint:** `GET /api/clinical-notes/{NOTE_ID}/pdf`
- Verify an authorized user receives `application/pdf`; draft exports are labeled unapproved, approved exports show their status, and stale notes cannot be exported as current. Doctor B must receive `403 Forbidden`.

SOAP content and API responses are validated with Pydantic; export uses in-memory ReportLab rendering. Automated tests use SQLite and mock Gemini calls. They do not verify a live Gemini request, PostgreSQL JSONB behavior, applicable healthcare compliance, or production PDF review.

---

## 12. Prescription Drafting Test Cases

Apply the latest migration and use synthetic/non-sensitive consultation data. Prescription generation requires a completed transcript.

- Generate with `POST /api/consultations/{CONSULTATION_ID}/generate-prescription`.
- Expected status is `202 Accepted`. The first response may have `generation_status: "pending"`; poll `GET /api/prescriptions/{PRESCRIPTION_ID}` until `completed` or `failed`.
- Verify the completed response contains original AI data, transcript/extraction/SOAP source IDs, and missing fields. Source hashes are stored and compared server-side; they are not returned to the browser.
- Repeating the request for the same source while generation is pending/processing reuses the active draft rather than creating a duplicate.
- Verify another doctor receives `403 Forbidden`.
- Edit missing fields with `PUT /api/prescriptions/{PRESCRIPTION_ID}/items/{ITEM_ID}`.
- Mark under review with `POST /api/prescriptions/{PRESCRIPTION_ID}/review`.
- Approve with `POST /api/prescriptions/{PRESCRIPTION_ID}/approve`.
- Verify direct approval of a draft is rejected for AI-generated prescriptions and incomplete resolved fields cannot be approved.
- Reject with `POST /api/prescriptions/{PRESCRIPTION_ID}/reject`.
- Download with `GET /api/prescriptions/{PRESCRIPTION_ID}/pdf`; draft PDFs must contain the unapproved warning and approved PDFs must contain approval details.
- Edit or regenerate the source transcript, extraction, or SOAP note. The AI prescription must become `is_outdated: true`; review, approval, and PDF export must return `409 Conflict` until a fresh draft is generated.
- Verify authenticated PDF downloads create an audit record without storing clinical text.

Test explicit orders, discussed-only medications, existing/past medications, missing dosage/frequency/duration/quantity, unclear names, and invalid Gemini JSON. The test suite uses mocked Gemini behavior and isolated SQLite; it does not claim live model, drug-safety, or PostgreSQL validation.

---

## 13. Dashboard Summary & Audit Log Verification

### TC-DASH-01: Fetch Live Dashboard Summary
- **Endpoint:** `GET /api/dashboard/summary`
- **Auth:** `TOKEN_1`
- **Expected Status:** `200 OK`
- **Verify:**
  - `total_patients`, `total_consultations`, `notes_pending_approval`, and `approved_prescriptions_count` reflect real database rows.
  - `recent_consultations` shows up to 5 latest consultations for Doctor A.
  - `recent_activity` shows recent `audit_logs` entries (no passwords, tokens, or sensitive clinical text).

---

## 14. Quick PowerShell Smoke Test Script

Run this after starting the backend to verify health, registration, login, and protected access:

```powershell
$base = "http://127.0.0.1:8000"

# 1. Health checks
Invoke-RestMethod "$base/api/health"
Invoke-RestMethod "$base/api/health/db"

# 2. Register doctor (ignore 409 if already registered)
try {
  Invoke-RestMethod -Method Post -Uri "$base/api/auth/register" -ContentType "application/json" -Body (@{
    full_name = "Dr. Smoke Test"
    email     = "smoke.doctor@example.com"
    password  = "StrongPass123!"
  } | ConvertTo-Json)
} catch {
  Write-Host "User may already exist: $($_.Exception.Response.StatusCode)"
}

# 3. Login and grab JWT token
$login = Invoke-RestMethod -Method Post -Uri "$base/api/auth/login" -ContentType "application/json" -Body (@{
  email    = "smoke.doctor@example.com"
  password = "StrongPass123!"
} | ConvertTo-Json)

$headers = @{ Authorization = "Bearer $($login.access_token)" }

# 4. Call protected endpoints
Invoke-RestMethod -Uri "$base/api/auth/me" -Headers $headers
Invoke-RestMethod -Uri "$base/api/dashboard/summary" -Headers $headers
```

---

## 15. Test Execution Checklist

- [ ] `GET /api/health` and `GET /api/health/db` return `200 OK`
- [ ] Registration always sets `role = doctor` and never exposes `hashed_password`
- [ ] Invalid login returns `401` and missing token returns `401`
- [ ] Doctor calling `GET /api/users` returns `403`
- [ ] Patient CRUD, search, pagination, and safe delete (`409` when linked) work
- [ ] Patient list/read/update/delete are owner/treating-doctor scoped; admin reassignment works
- [ ] Consultation ownership (IDOR `403`) and status transitions work
- [ ] Clinical notes start as `draft`, approve with timestamp, and block overwrites (`409`)
- [ ] Prescription AI generation returns `202`, polls to a terminal state, deduplicates active jobs, and rejects stale drafts
- [ ] Prescriptions & items work in `draft`, lock after `approved` (`409`), and preserve record on `cancel`
- [ ] Recordings & transcripts metadata enforce consultation ownership (`403`)
- [ ] `GET /api/dashboard/summary` returns live DB statistics and audit activity
