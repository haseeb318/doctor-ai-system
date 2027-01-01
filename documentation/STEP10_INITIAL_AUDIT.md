# Step 10 Initial System Audit

## Scope and baseline

This is the pre-stabilization inspection requested for Step 10. It reflects the checked-in project plus the existing uncommitted Step 9 worktree changes. The backend `.env` was not inspected. No real patient records, audio, API keys, or live Gemini requests were used.

The repository has React pages and service modules, FastAPI route/schema/model/service layers, Alembic migrations, and pytest tests. The workflow is integrated in the consultation recording page; the existing prescriptions page also supports manual prescription management.

## Verified baseline

| Check | Result |
| --- | --- |
| Backend pytest suite | 19 passed |
| Frontend production build | Passed |
| Frontend lint | Completed with existing React effect warnings |
| Alembic head | `b7c1d2e3f456` |
| Offline migration SQL generation | Passed; PostgreSQL was not contacted |
| PostgreSQL migration/application | Not run |
| Live Gemini / real-audio end-to-end run | Not run |
| Frontend automated test runner | No test script or frontend test suite found in `frontend/package.json` |

## Findings before stabilization

### High priority

1. **Patient API access is not doctor-scoped.** Patient list, get, update, and delete routes require authentication but do not check ownership. The `patients` model has no owner field. A doctor can therefore access patient records created by another doctor. Consultation access is scoped separately. Evidence: `backend/app/routes/patients.py`, `backend/app/services/patient_service.py`, `backend/app/models/patient.py`.
2. **Prescription generation is synchronous while the frontend request timeout is 15 seconds.** The endpoint calls Gemini in the request thread, but the shared Gemini timeout defaults to 300 seconds and Axios times out after 15 seconds. A slow Gemini response can appear as a failed request while the server continues creating a prescription, and retrying can create duplicate drafts. Evidence: `backend/app/routes/prescriptions.py`, `backend/app/services/prescription_service.py`, `backend/app/services/gemini_client_service.py`, `frontend/src/services/api.js`.
3. **Existing AI prescription drafts are not invalidated when source transcript/extraction/SOAP data changes.** Transcript and extraction mutations invalidate extraction/SOAP records, but no equivalent prescription invalidation hook was found. A prior AI prescription may remain approvable after its source has changed. Evidence: transcript/extraction mutation routes and prescription model/routes.

### Medium priority

4. **Background AI completion/failure audit events often use `user_id=None`.** Queue events capture the requester, but transcription, extraction, and SOAP background service events do not preserve or record the initiating user. This weakens attribution for completion/failure events. Evidence: `backend/app/services/gemini_transcription_service.py`, `backend/app/services/medical_extraction_service.py`, `backend/app/services/soap_note_service.py`.
5. **Background processing is in-process, not durable.** FastAPI background tasks can be interrupted by a restart and are not a persistent queue. This limitation is documented, but production restart recovery is not implemented.
6. **JWTs are stored in browser `localStorage`.** The frontend documents this tradeoff; an XSS issue could expose the bearer token. No cookie-based session migration was undertaken during this audit.
7. **PDF download audit events were not found.** Prescription and clinical-note downloads are authenticated, but the PDF routes do not record download events.

### Test and evaluation limitations

8. **No human-reviewed AI reference corpus is present.** Therefore WER, field precision/recall/F1, SOAP factuality, and prescription unsupported-order metrics cannot be responsibly calculated. No accuracy percentages are claimed.
9. **Existing tests use isolated SQLite and mocked AI behavior for workflow coverage.** They do not establish PostgreSQL JSONB/migration behavior, Gemini model availability, real audio transcription quality, browser microphone behavior, or a real end-to-end workflow.
10. **No frontend unit or end-to-end test suite is configured.** Production build and lint are available; no automated browser test setup was found.

## Security observations

- Password storage uses bcrypt; JWT signature and expiration validation are enabled, and protected routes resolve active users from the database.
- Audio upload uses extension and content-signature checks, a size limit, generated storage keys, private storage, and consultation authorization. Audio streaming is authenticated.
- PDF routes enforce prescription/note access checks and return private, non-cached responses.
- Registration is publicly available but assigns only the doctor role. Whether public doctor registration is appropriate is a deployment policy decision; production deployment should restrict account creation if required.
- No regulatory or healthcare privacy compliance assessment was performed. Gemini processing requires applicable consent, institutional approval, and data-processing review before real patient data is used.

## Stabilization order

1. Scope patient access to an explicit owner without deleting or reassigning records unsafely.
2. Make prescription generation asynchronous and duplicate-safe.
3. Invalidate stale AI prescription drafts on source changes and block their approval/export as current.
4. Improve audit attribution and record sensitive-document downloads without adding clinical content to logs.
5. Add focused regression tests and final documentation. Keep real-Gemini evaluation and production PostgreSQL/browser demonstrations marked unverified unless performed with authorized test resources.

## Resolution status

| Finding | Status after Step 10 implementation |
| --- | --- |
| Patient access was not scoped | **Resolved in code.** New patient rows are doctor-owned; doctors can access their own records and records for patients with their consultations. Admins can reassign ownerless/ambiguous records. The migration backfills only patients whose historical consultations identify exactly one doctor. |
| Prescription Gemini request could outlast the browser timeout and duplicate drafts | **Resolved for request handling.** Drafts are persisted as pending and generated with a FastAPI background task. A source-version match reuses an active pending/processing job, and the UI polls status. This is still an in-process, non-durable queue. |
| AI prescriptions could remain actionable after source changes | **Resolved in code.** Transcript, extraction, and SOAP mutation/completion paths mark active AI drafts outdated. Exact source IDs and hashes are checked again before review, approval, and PDF export. |
| Background completion/failure attribution was missing | **Improved.** Queue events preserve the request actor; completion/failure events use the consultation's responsible doctor where available. This is not a durable initiating-user identity for an administrator-queued job. |
| PDF downloads were not audited | **Resolved in code.** Clinical-note and prescription PDF download actions record the authenticated user and document ID, not clinical content. |
| No human-reviewed AI reference corpus or frontend automation | **Unresolved / not measured.** See `STEP10_STABILIZATION_REPORT.md`; no accuracy figures are inferred from mocked tests. |
| PostgreSQL/Gemini/real-audio workflows were not verified | **Unresolved / not run.** Offline migration SQL generation and SQLite regression tests are not substitutes for applying migrations to PostgreSQL or exercising real Gemini/audio. |

See [STEP10_STABILIZATION_REPORT.md](./STEP10_STABILIZATION_REPORT.md) for the final verification record and remaining operational limitations.
