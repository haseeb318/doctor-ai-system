"""Prescription and prescription item API routes."""

from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from io import BytesIO
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.models.prescription import Prescription, PrescriptionItem, PrescriptionStatus
from app.models.user import User, UserRole
from app.models.consultation import Consultation
from app.models.patient import Patient
from app.models.audit_log import AuditLog
from app.schemas.prescription import (
    PrescriptionCreate,
    PrescriptionItemCreate,
    PrescriptionItemResponse,
    PrescriptionItemUpdate,
    PrescriptionResponse,
    PrescriptionUpdate,
)
from app.services.audit_service import log_activity
from app.services.consultation_service import (
    ensure_consultation_access,
    get_consultation_or_404,
)
from app.services.prescription_service import (
    PrescriptionGenerationError,
    get_prescription_sources,
    process_prescription_generation,
    prescription_source_hashes,
    prescription_sources_match,
    prescription_completeness_warnings,
)
from app.utils.dependencies import require_doctor_or_admin

router = APIRouter(prefix="/api/prescriptions", tags=["Prescriptions"])
consultation_router = APIRouter(prefix="/api/consultations", tags=["Prescriptions"])


def _get_prescription_or_404(
    db: Session,
    prescription_id: int,
    current_user: User,
) -> Prescription:
    rx = (
        db.query(Prescription)
        .options(selectinload(Prescription.items))
        .filter(Prescription.id == prescription_id)
        .first()
    )
    if not rx:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Prescription not found",
        )
    if current_user.role != UserRole.ADMIN and rx.doctor_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this prescription",
        )
    _refresh_prescription_staleness(db, rx)
    return rx


def _ensure_draft(rx: Prescription, action_description: str) -> None:
    if rx.status != PrescriptionStatus.DRAFT:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot {action_description} a prescription with status '{rx.status.value}'",
        )


def _ensure_prescription_current(db: Session, rx: Prescription) -> None:
    if rx.source_transcript_id is None:
        return
    if rx.generation_status != "completed":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Prescription generation is {rx.generation_status}. Wait for it to complete.",
        )
    _refresh_prescription_staleness(db, rx)
    if rx.is_outdated:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Prescription source data changed. Regenerate the draft before review or export.",
        )


def _refresh_prescription_staleness(db: Session, rx: Prescription) -> None:
    if (
        rx.source_transcript_id is None
        or rx.generation_status != "completed"
        or rx.is_outdated
    ):
        return
    try:
        transcript, extraction, soap_note, transcript_text = get_prescription_sources(
            db,
            rx.consultation_id,
        )
        if prescription_sources_match(rx, transcript, extraction, soap_note, transcript_text):
            return
    except PrescriptionGenerationError:
        pass
    rx.is_outdated = True
    db.commit()


@consultation_router.post(
    "/{consultation_id}/generate-prescription",
    response_model=PrescriptionResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def generate_consultation_prescription(
    consultation_id: int,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(require_doctor_or_admin),
    db: Session = Depends(get_db),
):
    """Queue one AI-assisted prescription draft from current source records."""
    consultation = (
        db.query(Consultation)
        .filter(Consultation.id == consultation_id)
        .with_for_update()
        .first()
    )
    if consultation is None:
        raise HTTPException(status_code=404, detail="Consultation not found")
    ensure_consultation_access(consultation, current_user)
    try:
        transcript, extraction, soap_note, transcript_text = get_prescription_sources(
            db, consultation.id
        )
    except PrescriptionGenerationError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error

    source_transcript_hash, source_extraction_hash, source_soap_hash = (
        prescription_source_hashes(transcript, extraction, soap_note, transcript_text)
    )
    existing = (
        db.query(Prescription)
        .options(selectinload(Prescription.items))
        .filter(
            Prescription.consultation_id == consultation.id,
            Prescription.source_transcript_id == transcript.id,
            Prescription.source_medical_extraction_id
            == (extraction.id if extraction is not None else None),
            Prescription.source_soap_note_id
            == (soap_note.id if soap_note is not None else None),
            Prescription.source_transcript_hash == source_transcript_hash,
            Prescription.source_extraction_hash == source_extraction_hash,
            Prescription.source_soap_hash == source_soap_hash,
            Prescription.generation_status.in_(("pending", "processing")),
            Prescription.is_outdated.is_(False),
        )
        .order_by(Prescription.id.desc())
        .first()
    )
    if existing is not None:
        return existing

    rx = Prescription(
        consultation_id=consultation.id,
        doctor_id=consultation.doctor_id,
        patient_id=consultation.patient_id,
        status=PrescriptionStatus.DRAFT,
        generation_status="pending",
        source_transcript_id=transcript.id,
        source_soap_note_id=soap_note.id if soap_note is not None else None,
        source_medical_extraction_id=extraction.id if extraction is not None else None,
        source_transcript_hash=source_transcript_hash,
        source_extraction_hash=source_extraction_hash,
        source_soap_hash=source_soap_hash,
        corrected_data=None,
        is_outdated=False,
    )
    db.add(rx)
    db.flush()
    db.add(
        AuditLog(
            user_id=current_user.id,
            action="PRESCRIPTION_AI_DRAFT_QUEUED",
            entity_type="prescription",
            entity_id=rx.id,
            details=f"Queued AI prescription draft for consultation {consultation.id}",
        )
    )
    db.commit()
    db.refresh(rx)
    background_tasks.add_task(process_prescription_generation, rx.id)
    return _get_prescription_or_404(db, rx.id, current_user)


@consultation_router.get(
    "/{consultation_id}/prescriptions",
    response_model=list[PrescriptionResponse],
)
def list_consultation_prescriptions(
    consultation_id: int,
    current_user: User = Depends(require_doctor_or_admin),
    db: Session = Depends(get_db),
):
    consultation = get_consultation_or_404(db, consultation_id, current_user)
    query = db.query(Prescription).options(selectinload(Prescription.items)).filter(
        Prescription.consultation_id == consultation.id
    )
    if current_user.role != UserRole.ADMIN:
        query = query.filter(Prescription.doctor_id == current_user.id)
    return query.order_by(Prescription.created_at.desc(), Prescription.id.desc()).all()


@router.post("", response_model=PrescriptionResponse, status_code=status.HTTP_201_CREATED)
def create_prescription(
    payload: PrescriptionCreate,
    current_user: User = Depends(require_doctor_or_admin),
    db: Session = Depends(get_db),
):
    """Create a prescription draft (and optional medication items)."""
    consultation = get_consultation_or_404(db, payload.consultation_id, current_user)
    if payload.patient_id != consultation.patient_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Prescription patient_id must match the consultation's patient",
        )

    doctor_id = consultation.doctor_id if current_user.role == UserRole.ADMIN else current_user.id
    rx = Prescription(
        consultation_id=consultation.id,
        doctor_id=doctor_id,
        patient_id=consultation.patient_id,
        status=PrescriptionStatus.DRAFT,
        instructions=payload.instructions,
        approved_at=None,
    )
    db.add(rx)
    db.flush()

    for item_data in payload.items:
        db.add(PrescriptionItem(prescription_id=rx.id, **item_data.model_dump()))

    db.commit()
    db.refresh(rx)

    log_activity(
        db,
        user_id=current_user.id,
        action="PRESCRIPTION_CREATED",
        entity_type="prescription",
        entity_id=rx.id,
        details=f"Created draft prescription with {len(payload.items)} item(s)",
    )
    return _get_prescription_or_404(db, rx.id, current_user)


@router.get("", response_model=list[PrescriptionResponse])
def list_prescriptions(
    consultation_id: int | None = Query(default=None, gt=0),
    patient_id: int | None = Query(default=None, gt=0),
    status_filter: PrescriptionStatus | None = Query(default=None, alias="status"),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_doctor_or_admin),
    db: Session = Depends(get_db),
):
    """List prescriptions scoped to the authenticated doctor (or all for admin)."""
    query = db.query(Prescription).options(selectinload(Prescription.items))
    if current_user.role != UserRole.ADMIN:
        query = query.filter(Prescription.doctor_id == current_user.id)
    if consultation_id is not None:
        query = query.filter(Prescription.consultation_id == consultation_id)
    if patient_id is not None:
        query = query.filter(Prescription.patient_id == patient_id)
    if status_filter is not None:
        query = query.filter(Prescription.status == status_filter)
    return (
        query.order_by(Prescription.created_at.desc(), Prescription.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )


@router.get("/{prescription_id}", response_model=PrescriptionResponse)
def get_prescription(
    prescription_id: int,
    current_user: User = Depends(require_doctor_or_admin),
    db: Session = Depends(get_db),
):
    """Get a prescription and its items (ownership enforced)."""
    return _get_prescription_or_404(db, prescription_id, current_user)


@router.put("/{prescription_id}", response_model=PrescriptionResponse)
def update_prescription(
    prescription_id: int,
    payload: PrescriptionUpdate,
    current_user: User = Depends(require_doctor_or_admin),
    db: Session = Depends(get_db),
):
    """Update a draft or under-review prescription header."""
    rx = _get_prescription_or_404(db, prescription_id, current_user)
    if rx.status not in (PrescriptionStatus.DRAFT, PrescriptionStatus.UNDER_REVIEW):
        raise HTTPException(status_code=409, detail="Approved, rejected, and cancelled prescriptions cannot be modified.")

    updates = payload.model_dump(exclude_unset=True)
    # Force status transitions through /approve and /cancel endpoints
    updates.pop("status", None)
    updates.pop("approved_at", None)

    for field, value in updates.items():
        setattr(rx, field, value)

    if rx.source_transcript_id is not None:
        rx.corrected_data = {
            "instructions": rx.instructions,
            "items": [
                {
                    "medicine_name": item.medicine_name,
                    "strength": item.strength,
                    "dosage": item.dosage,
                    "route": item.route,
                    "frequency": item.frequency,
                    "duration": item.duration,
                    "quantity": item.quantity,
                    "instructions": item.additional_instructions,
                    "source_text": item.source_text,
                    "missing_fields": item.missing_fields or [],
                    "confidence": item.confidence,
                }
                for item in rx.items
            ],
        }

    db.commit()
    db.refresh(rx)

    log_activity(
        db,
        user_id=current_user.id,
        action="PRESCRIPTION_UPDATED",
        entity_type="prescription",
        entity_id=rx.id,
        details=f"Updated draft prescription fields: {', '.join(sorted(updates.keys())) or 'none'}",
    )
    return _get_prescription_or_404(db, rx.id, current_user)


@router.post("/{prescription_id}/approve", response_model=PrescriptionResponse)
def approve_prescription(
    prescription_id: int,
    current_user: User = Depends(require_doctor_or_admin),
    db: Session = Depends(get_db),
):
    """Approve a prescription only after explicit review and completeness checks."""
    rx = _get_prescription_or_404(db, prescription_id, current_user)
    if rx.status == PrescriptionStatus.APPROVED:
        raise HTTPException(status_code=409, detail="Prescription is already approved")
    if rx.status not in (PrescriptionStatus.DRAFT, PrescriptionStatus.UNDER_REVIEW):
        raise HTTPException(status_code=409, detail=f"Cannot approve prescription with status '{rx.status.value}'")
    if rx.source_transcript_id is not None:
        _ensure_prescription_current(db, rx)
        if rx.status != PrescriptionStatus.UNDER_REVIEW:
            raise HTTPException(
                status_code=409,
                detail="Mark the AI-generated prescription under review before approval.",
            )
        warnings = prescription_completeness_warnings(rx)
        if warnings:
            raise HTTPException(
                status_code=409,
                detail="Prescription cannot be approved until missing or unclear fields are resolved: "
                + " ".join(warnings),
            )

    rx.status = PrescriptionStatus.APPROVED
    rx.approved_at = datetime.now(timezone.utc)
    rx.approved_by_user_id = current_user.id
    db.commit()
    db.refresh(rx)

    log_activity(
        db,
        user_id=current_user.id,
        action="PRESCRIPTION_APPROVED",
        entity_type="prescription",
        entity_id=rx.id,
        details=f"Approved prescription for consultation {rx.consultation_id}",
    )
    return _get_prescription_or_404(db, rx.id, current_user)


@router.post("/{prescription_id}/review", response_model=PrescriptionResponse)
def mark_prescription_under_review(
    prescription_id: int,
    current_user: User = Depends(require_doctor_or_admin),
    db: Session = Depends(get_db),
):
    rx = _get_prescription_or_404(db, prescription_id, current_user)
    if rx.status != PrescriptionStatus.DRAFT:
        raise HTTPException(status_code=409, detail="Only draft prescriptions can be marked under review")
    _ensure_prescription_current(db, rx)
    rx.status = PrescriptionStatus.UNDER_REVIEW
    db.commit()
    db.refresh(rx)
    log_activity(
        db,
        user_id=current_user.id,
        action="PRESCRIPTION_REVIEW_STARTED",
        entity_type="prescription",
        entity_id=rx.id,
        details=f"Marked prescription {rx.id} under review",
    )
    return _get_prescription_or_404(db, rx.id, current_user)


@router.post("/{prescription_id}/reject", response_model=PrescriptionResponse)
def reject_prescription(
    prescription_id: int,
    reason: str | None = Query(default=None, max_length=2000),
    current_user: User = Depends(require_doctor_or_admin),
    db: Session = Depends(get_db),
):
    rx = _get_prescription_or_404(db, prescription_id, current_user)
    if rx.status not in (PrescriptionStatus.DRAFT, PrescriptionStatus.UNDER_REVIEW):
        raise HTTPException(status_code=409, detail="Only draft or under-review prescriptions can be rejected")
    rx.status = PrescriptionStatus.REJECTED
    rx.rejected_at = datetime.now(timezone.utc)
    rx.rejected_by_user_id = current_user.id
    rx.rejection_reason = reason.strip() if reason and reason.strip() else None
    db.commit()
    db.refresh(rx)
    log_activity(
        db,
        user_id=current_user.id,
        action="PRESCRIPTION_REJECTED",
        entity_type="prescription",
        entity_id=rx.id,
        details=f"Rejected prescription {rx.id}",
    )
    return _get_prescription_or_404(db, rx.id, current_user)


@router.get("/{prescription_id}/pdf")
def download_prescription_pdf(
    prescription_id: int,
    current_user: User = Depends(require_doctor_or_admin),
    db: Session = Depends(get_db),
):
    rx = _get_prescription_or_404(db, prescription_id, current_user)
    consultation = get_consultation_or_404(db, rx.consultation_id, current_user)
    patient = db.query(Patient).filter(Patient.id == rx.patient_id).first()
    doctor = db.query(User).filter(User.id == rx.doctor_id).first()
    if patient is None or doctor is None:
        raise HTTPException(status_code=404, detail="Prescription details are unavailable")
    if rx.status in (PrescriptionStatus.REJECTED, PrescriptionStatus.CANCELLED):
        raise HTTPException(
            status_code=409,
            detail="Rejected or cancelled prescriptions cannot be exported.",
        )
    _ensure_prescription_current(db, rx)
    from app.services.prescription_pdf_service import render_prescription_pdf

    pdf_content = render_prescription_pdf(rx, consultation, patient, doctor)
    log_activity(
        db,
        user_id=current_user.id,
        action="PRESCRIPTION_PDF_DOWNLOADED",
        entity_type="prescription",
        entity_id=rx.id,
        details=f"Downloaded prescription PDF {rx.id}",
    )
    return StreamingResponse(
        BytesIO(pdf_content),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="prescription-{rx.id}.pdf"',
            "Cache-Control": "private, no-store",
        },
    )


@router.post("/{prescription_id}/cancel", response_model=PrescriptionResponse)
def cancel_prescription(
    prescription_id: int,
    current_user: User = Depends(require_doctor_or_admin),
    db: Session = Depends(get_db),
):
    """Cancel a draft or approved prescription while preserving the record."""
    rx = _get_prescription_or_404(db, prescription_id, current_user)
    if rx.status == PrescriptionStatus.CANCELLED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Prescription is already cancelled",
        )

    previous_status = rx.status
    rx.status = PrescriptionStatus.CANCELLED
    db.commit()
    db.refresh(rx)

    log_activity(
        db,
        user_id=current_user.id,
        action="PRESCRIPTION_CANCELLED",
        entity_type="prescription",
        entity_id=rx.id,
        details=f"Cancelled prescription (previous status: {previous_status.value})",
    )
    return _get_prescription_or_404(db, rx.id, current_user)


@router.post(
    "/{prescription_id}/items",
    response_model=PrescriptionItemResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_prescription_item(
    prescription_id: int,
    payload: PrescriptionItemCreate,
    current_user: User = Depends(require_doctor_or_admin),
    db: Session = Depends(get_db),
):
    """Add a medication item to a draft prescription."""
    rx = _get_prescription_or_404(db, prescription_id, current_user)
    if rx.status not in (PrescriptionStatus.DRAFT, PrescriptionStatus.UNDER_REVIEW):
        raise HTTPException(status_code=409, detail="Cannot add items to a finalized prescription")

    item = PrescriptionItem(prescription_id=rx.id, **payload.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)
    if rx.source_transcript_id is not None:
        rx.corrected_data = {
            "instructions": rx.instructions,
            "items": [
                {
                    "medicine_name": existing.medicine_name,
                    "strength": existing.strength,
                    "dosage": existing.dosage,
                    "route": existing.route,
                    "frequency": existing.frequency,
                    "duration": existing.duration,
                    "quantity": existing.quantity,
                    "instructions": existing.additional_instructions,
                    "source_text": existing.source_text,
                    "missing_fields": existing.missing_fields or [],
                    "confidence": existing.confidence,
                }
                for existing in rx.items
            ],
        }
        db.commit()

    log_activity(
        db,
        user_id=current_user.id,
        action="PRESCRIPTION_ITEM_ADDED",
        entity_type="prescription",
        entity_id=rx.id,
        details=f"Added item {item.id} to draft prescription",
    )
    return item


@router.put(
    "/{prescription_id}/items/{item_id}",
    response_model=PrescriptionItemResponse,
)
def update_prescription_item(
    prescription_id: int,
    item_id: int,
    payload: PrescriptionItemUpdate,
    current_user: User = Depends(require_doctor_or_admin),
    db: Session = Depends(get_db),
):
    """Update a medication item inside a draft prescription."""
    rx = _get_prescription_or_404(db, prescription_id, current_user)
    if rx.status not in (PrescriptionStatus.DRAFT, PrescriptionStatus.UNDER_REVIEW):
        raise HTTPException(status_code=409, detail="Cannot modify items in a finalized prescription")

    item = (
        db.query(PrescriptionItem)
        .filter(
            PrescriptionItem.id == item_id,
            PrescriptionItem.prescription_id == rx.id,
        )
        .first()
    )
    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Prescription item not found",
        )

    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(item, field, value)
    db.commit()
    db.refresh(item)
    if rx.source_transcript_id is not None:
        rx.corrected_data = {
            "instructions": rx.instructions,
            "items": [
                {
                    "medicine_name": existing.medicine_name,
                    "strength": existing.strength,
                    "dosage": existing.dosage,
                    "route": existing.route,
                    "frequency": existing.frequency,
                    "duration": existing.duration,
                    "quantity": existing.quantity,
                    "instructions": existing.additional_instructions,
                    "source_text": existing.source_text,
                    "missing_fields": existing.missing_fields or [],
                    "confidence": existing.confidence,
                }
                for existing in rx.items
            ],
        }
        db.commit()

    log_activity(
        db,
        user_id=current_user.id,
        action="PRESCRIPTION_ITEM_UPDATED",
        entity_type="prescription",
        entity_id=rx.id,
        details=f"Updated item {item.id} in draft prescription",
    )
    return item
