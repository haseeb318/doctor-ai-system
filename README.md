# AI-Powered Doctor's Note Taker & Prescription System

A full-stack web application for AI-assisted clinical documentation and prescription drafting.

## Technology Stack

- **Frontend:** React.js (Vite), Tailwind CSS, Axios, React Router, Lucide React
- **Backend:** Python, FastAPI, Uvicorn, Pydantic, Google Gen AI SDK
- **Database:** PostgreSQL, SQLAlchemy, Alembic
- **Version Control:** Git

## Project Structure

```text
doctor-ai-system/
├── backend/
│   ├── app/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── routes/
│   │   ├── services/

│   │   ├── utils/
│   │   ├── __init__.py
│   │   ├── database.py
│   │   └── main.py
│   ├── tests/
│   ├── .env.example
│   ├── .gitignore
│   └── requirements.txt
├── frontend/
│   ├── public/
│   ├── src/
│   │   ├── components/
│   │   ├── context/
│   │   ├── hooks/
│   │   ├── pages/
│   │   ├── services/
│   │   ├── App.jsx
│   │   └── main.jsx
│   ├── .env.example
│   └── package.json
├── documentation/
├── .gitignore
└── README.md
```

## Prerequisites

- Python 3.10+
- Node.js 18+ and npm
- PostgreSQL
- Git

## Backend Setup (`backend/`)

1. Navigate to the backend folder:
   ```powershell
   cd backend
   ```
2. Create a virtual environment (if not already created):
   ```powershell
   python -m venv venv
   ```
3. Activate the virtual environment:
   - **Windows PowerShell:**
     ```powershell
     .\venv\Scripts\Activate.ps1
     ```
   - **Windows Command Prompt:**
     ```cmd
     venv\Scripts\activate.bat
     ```
   - **macOS / Linux:**
     ```bash
     source venv/bin/activate
     ```
4. Install dependencies:
   ```powershell
   pip install -r requirements.txt
   ```
5. Configure environment variables:
   - Copy `.env.example` to `.env` and update `DATABASE_URL` with your PostgreSQL credentials.
   - Set `GEMINI_API_KEY` to a Google Gemini API key in `backend/.env`. Keep it on the backend; never add it to frontend environment variables or source control.
   - `GEMINI_MODEL` defaults to `gemini-helium`, which accepts audio with accompanying transcription instructions. Change it only to a currently supported audio-capable model.
   - Optional: set `GEMINI_REQUEST_TIMEOUT_MS` (default `300000`), `RECORDINGS_STORAGE_DIR` (default `backend/storage/recordings` when launched from `backend/`), and `MAX_AUDIO_UPLOAD_BYTES` (default 50 MiB).
6. Apply database migrations:
   ```powershell
   alembic upgrade head
   ```
7. Start the backend server:
   ```powershell
   uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
   ```
8. Verify the health endpoint:
   - `GET http://127.0.0.1:8000/api/health`
   - Interactive API docs: `http://127.0.0.1:8000/docs`

## Frontend Setup (`frontend/`)

1. Navigate to the frontend folder:
   ```powershell
   cd frontend
   ```
2. Install dependencies:
   ```powershell
   npm install
   ```
3. Configure environment variables:
   - Copy `.env.example` to `.env` if needed (defaults to `http://127.0.0.1:8000/api`).
4. Start the development server:
   ```powershell
   npm run dev
   ```
5. Open the application in your browser:
   - `http://localhost:5173`

## PostgreSQL Manual Setup Note

PostgreSQL is not automatically provisioned. Before running database migrations:
1. Install PostgreSQL locally and ensure the service is running.
2. Create a database (e.g., `doctor_ai_db`).
3. Update `DATABASE_URL` in `backend/.env` with your PostgreSQL username, password, host, port, and database name.

## Gemini Audio Transcription

The consultation recordings page lets an authorized doctor request a transcript for a saved recording, view its processing state, and save a corrected version without overwriting the original Gemini transcript. Transcription is not started automatically when audio is uploaded. The frontend requires the doctor to confirm that required institutional/privacy approvals are in place before sending a recording to Gemini.

The backend validates the saved audio, sends it to Google Gemini using the Google Gen AI SDK and the configured `GEMINI_MODEL`, and stores the result and job status in PostgreSQL. Current upload validation supports WAV, MP3, M4A, and WebM. The 50 MiB upload default is controlled by `MAX_AUDIO_UPLOAD_BYTES`. Gemini API keys belong only in `backend/.env`; `.env.example` contains a placeholder, not a usable key.

Transcription APIs:

- `POST /api/recordings/{recording_id}/transcribe` — queue a transcription.
- `GET /api/recordings/{recording_id}/transcription` — retrieve status and transcript.
- `POST /api/recordings/{recording_id}/transcribe/retry` — retry a failed job.
- `PUT /api/transcripts/{transcript_id}` — save a correction separately from the original.

To configure:

1. Obtain a Gemini API key through [Google AI Studio](https://aistudio.google.com/app/apikey).
2. Add `GEMINI_API_KEY=...` to `backend/.env` and configure `GEMINI_MODEL=gemini-helium` (or another currently supported audio-capable model).
3. Install the backend dependencies with `pip install -r requirements.txt`, apply migrations with `alembic upgrade head`, and start FastAPI as shown above.
4. Start the frontend and open an authorized consultation's recording page. Upload or record and save audio, select **Transcribe Audio**, and review the generated transcript. Save corrections separately from the original.

The transcription job runs as a FastAPI background task in the application process; it is not a durable distributed queue. If the server stops during processing, the job may need operational recovery. Gemini API quotas, rate limits, model availability, and pricing can change and depend on the account and model; review Google's [audio guide](https://ai.google.dev/gemini-api/docs/audio), [model guide](https://ai.google.dev/gemini-api/docs/models), [rate limits](https://ai.google.dev/gemini-api/docs/rate-limits), and [pricing](https://ai.google.dev/gemini-api/docs/pricing).

Audio is sent to Google for processing. Before using real patient information, verify applicable institutional approvals, patient notice/consent, data-processing terms, retention, and legal/regulatory requirements. A UI confirmation or use of Gemini does not establish compliance. Temporary Gemini Files API uploads are deleted on a best-effort basis after the request.

## Medical Information Extraction

The consultation recordings page can extract explicitly stated information from the latest completed saved transcript. The backend sends the corrected transcript when available (otherwise the original) to the same configured Gemini model and validates the JSON response with Pydantic before saving it. Extracted data includes symptoms and status/negation, history, medication mentions, allergies, findings, vital signs, observations, follow-up statements, uncertainties, and missing information. It does not generate diagnoses, SOAP notes, prescriptions, or treatment recommendations.

Medical extraction APIs:

- `POST /api/consultations/{consultation_id}/extract-medical-info` — queue extraction from the latest completed transcript.
- `GET /api/consultations/{consultation_id}/medical-extraction` — retrieve the latest status and result, including whether its transcript version is outdated.
- `PUT /api/medical-extractions/{extraction_id}` — save validated doctor corrections separately from the immutable original AI extraction.

The `medical_extractions` PostgreSQL table uses JSONB for original and corrected structured data and stores the transcript ID, transcript snapshot/hash, model, status, and outdated flag. Apply the Step 7 migration with `alembic upgrade head`. Editing or replacing a transcript marks its associated extraction outdated; regenerate before relying on it. The UI displays the source transcript and marks extracted content as unverified until a doctor reviews it. Gemini results can omit information or misinterpret speech; validate all fields against the source transcript. An empty transcript cannot be extracted.

The API key and model settings are reused from Step 6 (`GEMINI_API_KEY`, `GEMINI_MODEL`, `GEMINI_REQUEST_TIMEOUT_MS`); no frontend key is required. Extraction runs in an in-process FastAPI background task, so it is not durable across server restarts. Tests use an isolated SQLite database; live Gemini and PostgreSQL behavior should be verified separately using synthetic/non-sensitive transcripts and a configured key.

Run the automated backend suite from `backend/` with `python -m pytest -q`. It tests schema validation, authorization, failure handling, transcript-version invalidation, persistence, and preservation of original extraction data using an isolated SQLite test database; it does not call Gemini.

## SOAP Note Generation, Review, and PDF Export

The consultation recordings page can queue a structured SOAP draft from the latest completed saved transcript and its current completed medical extraction. The backend sends both source versions to the already configured Gemini model and validates the JSON response with Pydantic. It does not create prescriptions or make independent diagnoses or treatment recommendations. The interface shows the transcript and extraction nearby, labels AI output as a draft, and requires a doctor to review the contents before approval.

SOAP endpoints:

- `POST /api/consultations/{consultation_id}/generate-soap` — queue generation; requires current transcript and extraction versions.
- `GET /api/consultations/{consultation_id}/soap-note` — retrieve the latest generated version and its status.
- `POST /api/soap-notes/{note_id}/regenerate` — create a new version without overwriting prior notes.
- `PUT /api/clinical-notes/{note_id}` — edit the generated structured SOAP content or mark the saved version under review. The original AI content is retained separately.
- `POST /api/clinical-notes/{note_id}/approve` — approve a current, completed SOAP draft after it has been marked under review.
- `GET /api/clinical-notes/{note_id}/pdf` — download a privately generated PDF. Draft exports are prominently labeled unapproved; outdated versions cannot be exported as current.

Step 8 extends the existing `clinical_notes` table; it does not create a second note table. The Alembic migration adds transcript/extraction source references and snapshots, structured original/corrected JSONB, model and generation status, freshness hashes, review status, and approval actor. Apply it using `alembic upgrade head` from `backend/`. PDF generation uses ReportLab (installed through `pip install -r requirements.txt`) and renders in memory; no PDF file or public URL is stored.

Changing a transcript or extraction marks generated SOAP notes outdated. The API also checks source IDs and hashes before edits, approval, and export. Regeneration creates a separate note row, preserving prior and approved versions. Generation and review actions are recorded in the audit log without storing transcript/audio contents there. Gemini calls run in FastAPI's in-process background task mechanism, not a durable queue; a process restart may interrupt work. Gemini availability, quotas, data-processing terms, and costs depend on the configured account/model. Verify applicable clinical, institutional, privacy, and consent requirements before processing real patient data.

The SOAP APIs, schema validation, access controls, source invalidation, approval lifecycle, and PDF output are covered by the backend test suite. Tests use SQLite and mocked Gemini behavior; they do not verify a live Gemini request or PostgreSQL-specific JSONB behavior. The UI build and lint commands are `npm run build` and `npm run lint` from `frontend/`.

## AI Prescription Drafting

The consultation page includes an AI prescription drafting workflow that uses the latest completed transcript, the latest current medical extraction when available, and the latest current SOAP note when available. Gemini receives those sources and may return only explicitly ordered medication information. It does not independently prescribe, calculate doses, choose alternatives, or approve orders.

Prescription APIs:

- `POST /api/consultations/{consultation_id}/generate-prescription`
- `GET /api/consultations/{consultation_id}/prescriptions`
- `GET /api/prescriptions/{prescription_id}`
- `PUT /api/prescriptions/{prescription_id}`
- `POST /api/prescriptions/{prescription_id}/review`
- `POST /api/prescriptions/{prescription_id}/approve`
- `POST /api/prescriptions/{prescription_id}/reject`
- `GET /api/prescriptions/{prescription_id}/pdf`
- Existing item add/edit endpoints remain available for draft or under-review prescriptions.

AI drafts preserve `original_ai_data` separately from doctor-edited `corrected_data`. Prescription statuses include draft, under_review, approved, rejected, and cancelled. AI prescriptions must be marked under review before approval, and an approval is blocked until the doctor resolves missing or unclear medication fields. Manual prescriptions retain the legacy workflow.

PDF exports use ReportLab and include patient, consultation, doctor, medication, status, approval, and source-context details when available. Draft PDFs are visibly labeled as not valid approved prescriptions. Rejected and cancelled prescriptions cannot be exported.

Apply the latest migration from `backend/` with:

```powershell
alembic upgrade head
```

Gemini configuration remains backend-only through `GEMINI_API_KEY`, `GEMINI_MODEL`, and `GEMINI_REQUEST_TIMEOUT_MS`. Live prescription output must be tested with synthetic/non-sensitive consultation data. The system does not provide comprehensive allergy, interaction, dose-safety, or drug-database validation.

## Step 10 — Stabilization and Evaluation

Step 10 scopes patient access to the owning doctor, preserves access for doctors with an existing consultation, and reserves reassignment of legacy records to administrators. Gemini prescription generation is queued asynchronously, duplicate active jobs for the same source version are reused, and transcript/extraction/SOAP edits invalidate generated drafts. Stale drafts cannot be approved or exported as current. The frontend polls job status. AI job completion and PDF downloads are audited without logging clinical contents.

Apply the new database changes with `alembic upgrade head` from `backend/`. The migration leaves patients with ambiguous historical doctor ownership unassigned; an administrator must assign a doctor with `PUT /api/patients/{patient_id}` and `{"owner_user_id": <doctor_id>}`. Historical treating doctors retain access to patients they have consulted.

See [the Step 10 stabilization and evaluation report](documentation/STEP10_STABILIZATION_REPORT.md) for architecture and data-flow diagrams, security notes, test results, and AI evaluation limitations. Automated backend tests use SQLite and mocked Gemini output. No live Gemini request, real patient audio, reference-labeled clinical dataset, or PostgreSQL migration/application was run as part of this work; no AI accuracy metrics are claimed. FastAPI background tasks are in-process and are not a durable queue.
