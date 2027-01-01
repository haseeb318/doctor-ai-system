"""Render authorized clinical notes as non-cached PDF downloads."""

from html import escape
from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.models.clinical_note import ClinicalNote, ClinicalNoteStatus
from app.models.consultation import Consultation
from app.models.patient import Patient
from app.models.user import User


SECTION_LABELS = {
    "subjective": "Subjective",
    "objective": "Objective",
    "assessment": "Assessment",
    "plan": "Plan",
}


def _paragraph_text(value: object) -> str:
    text = escape(str(value)).replace("\n", "<br/>")
    return text or "Not documented"


def _add_soap_section(story: list, title: str, section: dict, styles) -> None:
    story.append(Paragraph(escape(title), styles["Heading2"]))
    if not section:
        story.append(Paragraph("Not documented", styles["BodyText"]))
        return

    for field, value in section.items():
        label = field.replace("_", " ").title()
        story.append(Paragraph(escape(label), styles["Heading3"]))
        if isinstance(value, list):
            if not value:
                story.append(Paragraph("Not documented", styles["BodyText"]))
            for item in value:
                if isinstance(item, dict):
                    text = item.get("text")
                    if text is None:
                        text = ", ".join(
                            f"{key.replace('_', ' ').title()}: {entry}"
                            for key, entry in item.items()
                            if entry not in (None, "")
                        )
                    source = item.get("source")
                    context = item.get("context")
                    suffix = " · ".join(
                        str(part) for part in (source, context) if part
                    )
                    rendered = f"{text} ({suffix})" if suffix else text
                else:
                    rendered = item
                story.append(
                    Paragraph(f"&bull; {_paragraph_text(rendered)}", styles["BodyText"])
                )
        else:
            story.append(Paragraph(_paragraph_text(value), styles["BodyText"]))
        story.append(Spacer(1, 4))


def render_clinical_note_pdf(
    note: ClinicalNote,
    consultation: Consultation,
    patient: Patient,
    doctor: User,
) -> bytes:
    """Create a PDF in memory; no file or public URL is created."""
    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=0.7 * inch,
        leftMargin=0.7 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.65 * inch,
        title=f"Clinical note {note.id}",
        author=doctor.full_name,
    )
    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            name="DocumentTitle",
            parent=styles["Title"],
            alignment=TA_CENTER,
            textColor=colors.HexColor("#0f766e"),
            spaceAfter=14,
        )
    )
    story = [
        Paragraph("SOAP Clinical Note", styles["DocumentTitle"]),
        Paragraph(
            "APPROVED" if note.status == ClinicalNoteStatus.APPROVED else "DRAFT - NOT APPROVED",
            styles["Heading2"],
        ),
        Spacer(1, 6),
    ]
    metadata = [
        ["Patient", patient.full_name],
        ["Doctor", doctor.full_name],
        ["Consultation", f"#{consultation.id}"],
        ["Consultation date", consultation.consultation_date.isoformat()],
        ["Note created", note.created_at.isoformat()],
        ["Review status", note.review_status.replace("_", " ").title()],
    ]
    if note.transcript_id is not None:
        metadata.extend(
            [
                ["Transcript version", f"#{note.transcript_id}"],
                ["Extraction version", f"#{note.medical_extraction_id}"],
                ["Generation model", note.model_name or "Configured Gemini model"],
            ]
        )
    if note.approved_at is not None:
        metadata.append(["Approved at", note.approved_at.isoformat()])
    table = Table(
        [
            [
                Paragraph(f"<b>{_paragraph_text(label)}</b>", styles["BodyText"]),
                Paragraph(_paragraph_text(value), styles["BodyText"]),
            ]
            for label, value in metadata
        ],
        colWidths=[1.45 * inch, 5.15 * inch],
        hAlign="LEFT",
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
    story.extend([table, Spacer(1, 12)])

    soap = note.corrected_soap or note.generated_soap
    if soap:
        for key, label in SECTION_LABELS.items():
            _add_soap_section(story, label, soap.get(key) or {}, styles)
        missing = soap.get("missing_information") or []
        story.append(Paragraph("Missing Information", styles["Heading2"]))
        if missing:
            for item in missing:
                story.append(Paragraph(f"&bull; {_paragraph_text(item)}", styles["BodyText"]))
        else:
            story.append(Paragraph("Not documented", styles["BodyText"]))
    else:
        for key, label in SECTION_LABELS.items():
            story.append(Paragraph(escape(label), styles["Heading2"]))
            story.append(Paragraph(_paragraph_text(getattr(note, key)), styles["BodyText"]))

    if note.status != ClinicalNoteStatus.APPROVED:
        story.extend(
            [
                Spacer(1, 12),
                Paragraph(
                    "This document is an unapproved draft and requires review by an authorized doctor.",
                    styles["Italic"],
                ),
            ]
        )
    document.build(story)
    return buffer.getvalue()
