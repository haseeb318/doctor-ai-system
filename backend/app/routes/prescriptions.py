"""Prescription and prescription item API routes."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.models.prescription import Prescription, PrescriptionItem, PrescriptionStatus
from app.models.user import User, UserRole
from app.schemas.prescription import (
    PrescriptionCreate,
    PrescriptionItemCreate,
    PrescriptionItemResponse,
    PrescriptionItemUpdate,
    PrescriptionResponse,
    PrescriptionUpdate,
)
from app.services.audit_service import log_activity
from app.services.consultation_service import get_consultation_or_404
from app.utils.dependencies import require_doctor_or_admin

router = APIRouter(prefix="/api/prescriptions", tags=["Prescriptions"])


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
    return rx


def _ensure_draft(rx: Prescription, action_description: str) -> None:
    if rx.status != PrescriptionStatus.DRAFT:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot {action_description} a prescription with status '{rx.status.value}'",
        )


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
    """Update a draft prescription header. Approved/cancelled prescriptions are locked."""
    rx = _get_prescription_or_404(db, prescription_id, current_user)
    _ensure_draft(rx, "modify")

    updates = payload.model_dump(exclude_unset=True)
    # Force status transitions through /approve and /cancel endpoints
    updates.pop("status", None)
    updates.pop("approved_at", None)

    for field, value in updates.items():
        setattr(rx, field, value)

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
    """Approve a draft prescription and lock it from silent modification."""
    rx = _get_prescription_or_404(db, prescription_id, current_user)
    _ensure_draft(rx, "approve")

    rx.status = PrescriptionStatus.APPROVED
    rx.approved_at = datetime.now(timezone.utc)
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
    _ensure_draft(rx, "add items to")

    item = PrescriptionItem(prescription_id=rx.id, **payload.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)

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
    _ensure_draft(rx, "modify items in")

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

    log_activity(
        db,
        user_id=current_user.id,
        action="PRESCRIPTION_ITEM_UPDATED",
        entity_type="prescription",
        entity_id=rx.id,
        details=f"Updated item {item.id} in draft prescription",
    )
    return item
