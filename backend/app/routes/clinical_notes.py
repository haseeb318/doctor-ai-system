"""Clinical notes (SOAP) API routes."""

from datetime import datetime, timezone
from io import BytesIO

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.audit_log import AuditLog
from app.models.clinical_note import ClinicalNote, ClinicalNoteStatus
from app.models.consultation import Consultation
from app.models.patient import Patient
from app.models.user import User, UserRole
from app.schemas.clinical_note import (
    ClinicalNoteCreate,
    ClinicalNoteResponse,
    ClinicalNoteUpdate,
)
from app.schemas.soap_note import SoapNoteContent
from app.services.consultation_service import get_consultation_or_404
from app.services.audit_service import log_activity
from app.services.prescription_service import invalidate_prescription_drafts
from app.services.soap_note_service import format_soap_section, soap_note_is_outdated
from app.utils.dependencies import require_doctor_or_admin

router = APIRouter(prefix="/api/clinical-notes", tags=["Clinical Notes"])


def _get_note_or_404(db: Session, note_id: int, current_user: User) -> ClinicalNote:
    note = db.query(ClinicalNote).filter(ClinicalNote.id == note_id).first()
    if not note:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Clinical note not found",
        )
    if current_user.role != UserRole.ADMIN and note.doctor_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this clinical note",
        )
    return note


@router.post("", response_model=ClinicalNoteResponse, status_code=status.HTTP_201_CREATED)
def create_clinical_note(
    payload: ClinicalNoteCreate,
    current_user: User = Depends(require_doctor_or_admin),
    db: Session = Depends(get_db),
):
    """Create a new SOAP clinical note draft linked to a consultation."""
    consultation = get_consultation_or_404(db, payload.consultation_id, current_user)
    doctor_id = consultation.doctor_id if current_user.role == UserRole.ADMIN else current_user.id

    note = ClinicalNote(
        consultation_id=consultation.id,
        doctor_id=doctor_id,
        subjective=payload.subjective,
        objective=payload.objective,
        assessment=payload.assessment,
        plan=payload.plan,
        # New notes always start as draft; approval requires the explicit /approve endpoint
        status=ClinicalNoteStatus.DRAFT,
        approved_at=None,
        review_status="draft",
        generation_status="completed",
    )
    db.add(note)
    db.commit()
    db.refresh(note)

    log_activity(
        db,
        user_id=current_user.id,
        action="CLINICAL_NOTE_CREATED",
        entity_type="clinical_note",
        entity_id=note.id,
        details=f"Created draft SOAP note for consultation {consultation.id}",
    )
    return note


@router.get("", response_model=list[ClinicalNoteResponse])
def list_clinical_notes(
    consultation_id: int | None = Query(default=None, gt=0),
    status_filter: ClinicalNoteStatus | None = Query(default=None, alias="status"),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_doctor_or_admin),
    db: Session = Depends(get_db),
):
    """List clinical notes visible to the authenticated user."""
    query = db.query(ClinicalNote)
    if current_user.role != UserRole.ADMIN:
        query = query.filter(ClinicalNote.doctor_id == current_user.id)
    if consultation_id is not None:
        query = query.filter(ClinicalNote.consultation_id == consultation_id)
    if status_filter is not None:
        query = query.filter(ClinicalNote.status == status_filter)
    return (
        query.order_by(ClinicalNote.updated_at.desc(), ClinicalNote.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )


@router.get("/{note_id}", response_model=ClinicalNoteResponse)
def get_clinical_note(
    note_id: int,
    current_user: User = Depends(require_doctor_or_admin),
    db: Session = Depends(get_db),
):
    """Get a single clinical note (ownership enforced)."""
    return _get_note_or_404(db, note_id, current_user)


@router.put("/{note_id}", response_model=ClinicalNoteResponse)
def update_clinical_note(
    note_id: int,
    payload: ClinicalNoteUpdate,
    current_user: User = Depends(require_doctor_or_admin),
    db: Session = Depends(get_db),
):
    """Update a draft clinical note. Approved notes are immutable and cannot be overwritten."""
    note = _get_note_or_404(db, note_id, current_user)
    if note.status == ClinicalNoteStatus.APPROVED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Approved clinical notes cannot be modified. Create a new note draft instead.",
        )

    updates = payload.model_dump(exclude_unset=True)
    soap_content = updates.pop("soap_content", None)
    requested_review_status = updates.pop("review_status", None)
    # Prevent bypassing the /approve endpoint through PUT
    updates.pop("status", None)
    updates.pop("approved_at", None)

    is_generated = note.transcript_id is not None
    if is_generated and updates:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Generated SOAP notes must be edited using the structured soap_content field.",
        )
    if is_generated and (soap_content is not None or requested_review_status is not None):
        if note.generation_status != "completed":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Only completed SOAP notes can be edited or reviewed.",
            )
        if soap_note_is_outdated(db, note):
            note.is_outdated = True
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This SOAP note is outdated. Regenerate it before editing or reviewing.",
            )
        if soap_content is not None and requested_review_status == "under_review":
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Save SOAP edits as a draft, then mark the saved version under review.",
            )
        if soap_content is not None:
            content = (
                soap_content.model_dump(mode="json")
                if hasattr(soap_content, "model_dump")
                else dict(soap_content)
            )
            note.corrected_soap = content
            note.subjective = format_soap_section(content, "subjective")
            note.objective = format_soap_section(content, "objective")
            note.assessment = format_soap_section(content, "assessment")
            note.plan = format_soap_section(content, "plan")
            note.review_status = "draft"
        if requested_review_status is not None:
            note.review_status = requested_review_status

    for field, value in updates.items():
        setattr(note, field, value)

    action = "SOAP_NOTE_EDITED" if is_generated and soap_content is not None else "CLINICAL_NOTE_UPDATED"
    if is_generated and requested_review_status == "under_review":
        action = "SOAP_NOTE_REVIEW_STARTED"
    if is_generated and soap_content is not None:
        invalidate_prescription_drafts(db, note.consultation_id)
    db.add(
        AuditLog(
            user_id=current_user.id,
            action=action,
            entity_type="clinical_note",
            entity_id=note.id,
            details=f"Updated clinical note {note.id}",
        )
    )
    db.commit()
    db.refresh(note)

    return note


@router.post("/{note_id}/approve", response_model=ClinicalNoteResponse)
def approve_clinical_note(
    note_id: int,
    current_user: User = Depends(require_doctor_or_admin),
    db: Session = Depends(get_db),
):
    """Approve a draft clinical note and record the approval timestamp."""
    note = _get_note_or_404(db, note_id, current_user)
    if note.status == ClinicalNoteStatus.APPROVED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Clinical note is already approved",
        )

    if note.transcript_id is not None:
        if note.generation_status != "completed":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="SOAP generation must complete before the note can be approved.",
            )
        if soap_note_is_outdated(db, note):
            note.is_outdated = True
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This SOAP note is outdated. Regenerate it before approval.",
            )
        if note.review_status != "under_review":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Mark the current SOAP draft under review before approving it.",
            )
        content = note.corrected_soap or note.generated_soap
        try:
            SoapNoteContent.model_validate(content)
        except ValidationError as error:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="The SOAP note has unresolved validation errors and cannot be approved.",
            ) from error

    note.status = ClinicalNoteStatus.APPROVED
    note.review_status = "approved"
    note.approved_at = datetime.now(timezone.utc)
    note.approved_by_user_id = current_user.id
    db.add(
        AuditLog(
            user_id=current_user.id,
            action="SOAP_NOTE_APPROVED" if note.transcript_id is not None else "CLINICAL_NOTE_APPROVED",
            entity_type="clinical_note",
            entity_id=note.id,
            details=f"Approved clinical note for consultation {note.consultation_id}",
        )
    )
    db.commit()
    db.refresh(note)

    return note


@router.get("/{note_id}/pdf")
def export_clinical_note_pdf(
    note_id: int,
    current_user: User = Depends(require_doctor_or_admin),
    db: Session = Depends(get_db),
):
    """Create a private PDF export for an authorized clinical note."""
    note = _get_note_or_404(db, note_id, current_user)
    consultation = get_consultation_or_404(db, note.consultation_id, current_user)
    if note.generation_status != "completed":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only completed clinical notes can be exported.",
        )
    if note.transcript_id is not None and soap_note_is_outdated(db, note):
        if not note.is_outdated:
            note.is_outdated = True
            db.commit()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This SOAP note is outdated and cannot be exported as a current note.",
        )

    patient = db.query(Patient).filter(Patient.id == consultation.patient_id).first()
    doctor = db.query(User).filter(User.id == note.doctor_id).first()
    if patient is None or doctor is None:
        raise HTTPException(status_code=404, detail="Clinical note details are unavailable")
    from app.services.clinical_note_pdf_service import render_clinical_note_pdf

    pdf_content = render_clinical_note_pdf(note, consultation, patient, doctor)
    log_activity(
        db,
        user_id=current_user.id,
        action="CLINICAL_NOTE_PDF_DOWNLOADED",
        entity_type="clinical_note",
        entity_id=note.id,
        details=f"Downloaded clinical note PDF {note.id}",
    )
    return StreamingResponse(
        BytesIO(pdf_content),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="clinical-note-{note.id}.pdf"',
            "Cache-Control": "private, no-store",
        },
    )
