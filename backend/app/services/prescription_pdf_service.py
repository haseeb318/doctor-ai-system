"""Render prescription PDFs in memory for authenticated downloads."""

from html import escape
from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.models.consultation import Consultation
from app.models.patient import Patient
from app.models.prescription import Prescription
from app.models.user import User


def _text(value: object) -> str:
    return escape(str(value)).replace("\n", "<br/>") if value not in (None, "") else "Not documented"


def render_prescription_pdf(
    prescription: Prescription,
    consultation: Consultation,
    patient: Patient,
    doctor: User,
) -> bytes:
    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=0.65 * inch,
        leftMargin=0.65 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.65 * inch,
        title=f"Prescription {prescription.id}",
        author=doctor.full_name,
    )
    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            name="PrescriptionTitle",
            parent=styles["Title"],
            alignment=TA_CENTER,
            textColor=colors.HexColor("#0f766e"),
            spaceAfter=12,
        )
    )
    story = [Paragraph("Prescription", styles["PrescriptionTitle"])]
    if prescription.status.value == "approved":
        story.append(Paragraph("APPROVED PRESCRIPTION", styles["Heading2"]))
    else:
        story.append(
            Paragraph(
                "AI-GENERATED DRAFT — NOT A VALID APPROVED PRESCRIPTION",
                styles["Heading2"],
            )
        )

    metadata = [
        ["Doctor", doctor.full_name],
        ["Patient", patient.full_name],
        ["Patient date of birth", patient.date_of_birth.isoformat()],
        ["Prescription", f"Rx #{prescription.id}"],
        ["Consultation", f"#{consultation.id}"],
        ["Consultation date", consultation.consultation_date.isoformat()],
        ["Prescription date", prescription.created_at.isoformat()],
        ["Status", prescription.status.value.replace("_", " ").title()],
    ]
    if prescription.approved_at is not None:
        metadata.append(["Approved at", prescription.approved_at.isoformat()])
        metadata.append(["Approved by", f"User #{prescription.approved_by_user_id}"])
    if prescription.rejected_at is not None:
        metadata.append(["Rejected at", prescription.rejected_at.isoformat()])
        if prescription.rejection_reason:
            metadata.append(["Rejection reason", prescription.rejection_reason])

    table = Table(
        [
            [
                Paragraph(f"<b>{_text(label)}</b>", styles["BodyText"]),
                Paragraph(_text(value), styles["BodyText"]),
            ]
            for label, value in metadata
        ],
        colWidths=[1.55 * inch, 5.05 * inch],
    )
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f1f5f9")),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#cbd5e1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.extend([table, Spacer(1, 12), Paragraph("Medication orders", styles["Heading2"])])

    if not prescription.items:
        story.append(Paragraph("No medication orders documented.", styles["BodyText"]))
    for index, item in enumerate(prescription.items, start=1):
        story.append(Paragraph(f"{index}. {_text(item.medicine_name)}", styles["Heading3"]))
        details = [
            ("Strength", item.strength),
            ("Dosage", item.dosage),
            ("Route", item.route),
            ("Frequency", item.frequency),
            ("Duration", item.duration),
            ("Quantity", item.quantity),
            ("Instructions", item.additional_instructions),
        ]
        item_table = Table(
            [
                [
                    Paragraph(f"<b>{_text(label)}</b>", styles["BodyText"]),
                    Paragraph(_text(value), styles["BodyText"]),
                ]
                for label, value in details
            ],
            colWidths=[1.25 * inch, 5.35 * inch],
        )
        item_table.setStyle(
            TableStyle(
                [
                    ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#cbd5e1")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 6),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.extend([item_table, Spacer(1, 7)])
        if item.source_text:
            story.append(
                Paragraph(
                    f"<b>Source context:</b> {_text(item.source_text)}",
                    styles["BodyText"],
                )
            )

    if prescription.instructions:
        story.extend(
            [
                Spacer(1, 8),
                Paragraph("Additional instructions", styles["Heading2"]),
                Paragraph(_text(prescription.instructions), styles["BodyText"]),
            ]
        )
    document.build(story)
    return buffer.getvalue()
