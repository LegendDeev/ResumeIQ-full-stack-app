"""PDF report generator for resume analysis, job matches, and skill gaps (FR-7.3, TC-11)."""

import io
from typing import Any
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def generate_analysis_pdf(
    resume_filename: str,
    ats_score: int,
    ats_label: str,
    breakdown: dict[str, int],
    profile: dict[str, Any],
    suggestions: list[str],
    matches: list[dict[str, Any]],
) -> bytes:
    """Build a structured PDF report containing ATS score, matches, and skill gaps."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, rightMargin=40, leftMargin=40, topMargin=40, bottomMargin=40)
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Heading1"],
        fontSize=18,
        textColor=colors.HexColor("#1E3A5F"),
        spaceAfter=6,
    )
    h2_style = ParagraphStyle(
        "SectionHeading",
        parent=styles["Heading2"],
        fontSize=13,
        textColor=colors.HexColor("#0F766E"),
        spaceBefore=12,
        spaceAfter=6,
    )
    body = styles["BodyText"]

    story = [
        Paragraph("ResumeIQ - Analysis, Job Matches & Skill-Gap Report", title_style),
        Paragraph(f"<b>Resume File:</b> {resume_filename}", body),
        Paragraph(f"<b>Candidate:</b> {profile.get('name', 'Candidate')} ({profile.get('email', 'N/A')})", body),
        Paragraph(f"<b>Experience:</b> {profile.get('experience_years', 0)} years", body),
        Spacer(1, 10),
        Paragraph(f"ATS Compatibility Score: {ats_score} / 100 ({ats_label})", h2_style),
    ]

    breakdown_table = Table(
        [
            ["Component", "Score (%)"],
            ["Format & Structure", f"{breakdown.get('format', 0)}%"],
            ["Keywords & Skills", f"{breakdown.get('keywords', 0)}%"],
            ["Content Quality", f"{breakdown.get('content', 0)}%"],
            ["Completeness", f"{breakdown.get('completeness', 0)}%"],
        ],
        colWidths=[260, 140],
    )
    breakdown_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A5F")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#F8FAFC")),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(breakdown_table)
    story.append(Spacer(1, 8))

    skills = profile.get("skills") or []
    story.append(Paragraph("Extracted Skills", h2_style))
    story.append(Paragraph(", ".join(skills) if skills else "No skills extracted.", body))

    story.append(Paragraph("Improvement Suggestions", h2_style))
    if suggestions:
        for s in suggestions:
            story.append(Paragraph(f"• {s}", body))
    else:
        story.append(Paragraph("Your resume satisfies all core ATS checks.", body))

    story.append(Paragraph("Top Job Matches & Skill Gaps", h2_style))
    if matches:
        match_rows = [["Job Title", "Company", "Match", "Fit Label", "Missing Skills (Skill Gap)"]]
        for m in matches[:10]:
            missing = ", ".join(m.get("missing_skills") or []) or "None"
            match_rows.append(
                [
                    m.get("title", "")[:32],
                    (m.get("company") or "")[:22],
                    f"{m.get('score', 0)}%",
                    m.get("fit_label", ""),
                    missing[:55],
                ]
            )
        match_table = Table(match_rows, colWidths=[125, 85, 45, 70, 180])
        match_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A5F")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(match_table)
    else:
        story.append(Paragraph("No active job matches found.", body))

    doc.build(story)
    return buf.getvalue()
