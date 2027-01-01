# Step 10 — Stabilization and Evaluation Report

## Scope and verification limits

This report records the Step 10 changes and checks performed in this workspace. No `.env` values, patient data, audio, API credentials, or live Gemini output were inspected or used. The API tests use isolated in-memory SQLite and mocked Gemini responses.

## Architecture and data flow

```mermaid
flowchart LR
  Browser[React consultation UI] -->|JWT-authenticated API requests| API[FastAPI routes]
  API --> Auth[JWT and consultation authorization]
  API --> DB[(PostgreSQL)]
  API --> Queue[In-process background tasks]
  Queue --> Gemini[Google Gemini API]
  Queue --> DB
  API --> PrivateAudio[Private audio storage]
  API -->|Authenticated, no-store stream/PDF| Browser
```

```mermaid
flowchart TD
  Audio[Private recording] --> Transcript[Transcript version]
  Transcript --> Extraction[Medical extraction version]
  Transcript --> SOAP[SOAP draft]
  Extraction --> SOAP
  Transcript --> Rx[AI prescription draft]
  Extraction --> Rx
  SOAP --> Rx
  TranscriptEdit[Transcript edit/completion] --> Invalidate[Invalidate dependent drafts]
  ExtractionEdit[Extraction completion/correction] --> Invalidate
  SOAPEdit[SOAP completion/correction] --> Invalidate
  Invalidate --> Rx
  Rx --> DoctorReview[Doctor correction and review]
  DoctorReview --> Approval[Explicit approval]
```

## Data relationships

```mermaid
erDiagram
  USER ||--o{ PATIENT : owns
  USER ||--o{ CONSULTATION : assigned
  PATIENT ||--o{ CONSULTATION : has
  CONSULTATION ||--o{ AUDIO_RECORDING : records
  AUDIO_RECORDING ||--o{ TRANSCRIPT : transcribed_as
  CONSULTATION ||--o{ MEDICAL_EXTRACTION : extracted_for
  TRANSCRIPT ||--o{ MEDICAL_EXTRACTION : source_version
  CONSULTATION ||--o{ CLINICAL_NOTE : documented_in
  TRANSCRIPT ||--o{ CLINICAL_NOTE : source_version
  MEDICAL_EXTRACTION ||--o{ CLINICAL_NOTE : source_version
  CONSULTATION ||--o{ PRESCRIPTION : drafts
  TRANSCRIPT ||--o{ PRESCRIPTION : source_version
  MEDICAL_EXTRACTION ||--o{ PRESCRIPTION : source_version
  CLINICAL_NOTE ||--o{ PRESCRIPTION : source_version
  PRESCRIPTION ||--o{ PRESCRIPTION_ITEM : contains
  USER ||--o{ AUDIT_LOG : acts
```

## Stabilization changes

- Added nullable patient ownership and scoped patient list/read/update/delete and consultation creation. Doctors retain access if they own a patient or have an existing consultation for them. Administrators can reassign patient ownership to a doctor.
- Added a migration that backfills patient ownership only when all historical consultations identify one doctor. Patients with no consultation or multiple treating doctors remain ownerless until an administrator assigns an owner; no doctor is guessed.
- Changed Gemini prescription drafting to a `202 Accepted` job workflow with persisted pending/processing/completed/failed states, a browser status poll, safe persisted errors, and duplicate reuse for an active job with the same source IDs and hashes.
- Stored prescription transcript, extraction, and SOAP source IDs/hashes. Transcript/extraction/SOAP changes and generation invalidate active AI drafts; the backend also checks freshness before review, approval, and PDF export.
- Added completion/failure audit events associated with the consultation's responsible doctor where available, and audit entries for authenticated clinical-note and prescription PDF downloads. Audit details avoid transcript, audio, and clinical content.
- Preserved doctor edits and original AI output separately.

## API and migration changes

- Existing endpoint retained: `POST /api/consultations/{consultation_id}/generate-prescription`; it now returns `202 Accepted` and a persisted job/draft.
- Existing prescription listing/get endpoints return generation state and source freshness data; the frontend refreshes while a job is pending or processing.
- Existing review, approval, and PDF endpoints now reject incomplete generation or stale AI drafts.
- Existing patient endpoints now enforce patient owner/treating-doctor access. Administrators can set `owner_user_id` through `PUT /api/patients/{patient_id}`.
- Latest Alembic head: `d14e9f607a8b`. It adds patient ownership, prescription source extraction/hash columns, and non-null/default normalization for legacy `prescription_items.missing_fields`.
- Offline Alembic SQL generation passed. The migration was **not applied to a PostgreSQL database**.

## Security and privacy notes

- Audio remains in private backend storage; no public audio URLs or filesystem paths were added.
- Patient and consultation routes require authentication and ownership/consultation checks. Administrators retain administrative access.
- Background job logs contain IDs and exception types, not transcript/audio payloads or patient names.
- Prescription and clinical-note downloads remain authenticated and private/no-store, with document-download audit events.
- Gemini API keys remain backend-only. Sending a recording/transcript to Gemini requires institution-specific privacy, consent, and data-processing review; this implementation does not establish regulatory compliance.
- In-process background tasks can be interrupted by a process restart. A durable queue and recovery mechanism remain future operational work.

## Tests and results

| Check | Result |
| --- | --- |
| Backend pytest suite | **21 passed**, 1 existing Starlette deprecation warning |
| Frontend production build | **Passed** |
| Frontend lint | Completed with existing `react(set-state-in-effect)` warnings in Dashboard, Consultations, Prescriptions, ClinicalNotes, AuthContext, and SoapNotePanel. The Step 10 PrescriptionDraftPanel warning was removed. |
| Alembic head | `d14e9f607a8b` |
| Alembic offline SQL generation | **Passed**; no PostgreSQL connection made |
| Live PostgreSQL migration/application | **Not run** |
| Live Gemini call / real audio / browser microphone E2E | **Not run** |

Focused automated regressions cover patient owner/treating-doctor access, administrator reassignment, duplicate active prescription-job reuse, source invalidation, authorization, draft review/approval safeguards, PDF rendering, and prior clinical workflow behavior.

## AI evaluation

No authorized, human-reviewed reference corpus was provided. Consequently:

| Metric | Result |
| --- | --- |
| Speech-to-text WER/CER | Not measured |
| Medical extraction field precision/recall/F1 | Not measured |
| Unsupported prescription order rate | Not measured |
| Clinician-rated factuality or usability | Not measured |

Mocked schema/workflow tests verify application behavior, not Gemini accuracy or clinical safety. Do not report these as real-world model evaluation results. Evaluation requires consented, de-identified or synthetic recordings/transcripts, independently annotated references, clinician review, and an approved data-processing arrangement.

## Remaining limitations

- Background tasks are in-process rather than durable.
- PostgreSQL migration execution and PostgreSQL JSONB behavior remain unverified in this run.
- Gemini model availability, rate limits, cost, transcription quality, and medical extraction/prescription accuracy remain unverified here.
- No automated frontend unit or browser end-to-end suite is configured.
- Legacy patients with ambiguous/no historical treating doctor need explicit administrator ownership assignment.
- JWT storage in browser `localStorage` and public doctor registration remain deployment policy/security considerations documented in the initial audit.
