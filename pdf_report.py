from __future__ import annotations

import datetime
import io
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Image as RLImage,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


def generate_rca_pdf_bytes(
    case_metadata: dict[str, str],
    restoration_info: dict[str, Any] | None,
    material_info: dict[str, Any] | None,
    ranked_causes: list[dict[str, Any]],
    confirmatory_tests: list[dict[str, str]],
    tree_png_bytes: bytes | None = None,
) -> bytes:
    """Generate a professional Root Cause Analysis (RCA) PDF report using ReportLab."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title="Prostho Failure Forensics — Root Cause Analysis Report",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "TitleCustom",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=18,
        textColor=colors.HexColor("#0F172A"),
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "SubtitleCustom",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9.5,
        textColor=colors.HexColor("#475569"),
        spaceAfter=12,
    )
    h2_style = ParagraphStyle(
        "H2Custom",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=12.5,
        textColor=colors.HexColor("#0F766E"),
        spaceBefore=12,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "BodyCustom",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9.2,
        leading=13,
        textColor=colors.HexColor("#1E293B"),
    )
    small_style = ParagraphStyle(
        "SmallCustom",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.2,
        leading=11,
        textColor=colors.HexColor("#334155"),
    )

    story: list[Any] = []
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")

    story.append(Paragraph("Prostho Failure Forensics — Root Cause Analysis Report", title_style))
    story.append(
        Paragraph(
            f"Generated: {now_str} | Evidence-Based Prosthodontic Forensic Assessment",
            subtitle_style,
        )
    )

    # 1. Case Summary Table
    story.append(Paragraph("1. Clinical Case Profile", h2_style))
    case_rows = [
        ["Case / Patient Ref", case_metadata.get("case_id", "N/A"), "Tooth / Site", case_metadata.get("tooth_site", "N/A")],
        ["Restoration Type", case_metadata.get("restoration_name", "Any"), "Material Class", case_metadata.get("material_name", "Any")],
        ["Observed Failure Mode", case_metadata.get("failure_mode_name", "N/A"), "Time in Service", case_metadata.get("service_duration", "N/A")],
    ]
    case_table = Table(case_rows, colWidths=[36 * mm, 56 * mm, 32 * mm, 54 * mm])
    case_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F1F5F9")),
                ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#F1F5F9")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(case_table)

    if material_info:
        story.append(Spacer(1, 5))
        story.append(
            Paragraph(
                f"<b>Material Benchmark ({material_info['name']}):</b> "
                f"Flexural Strength: {material_info['flexural_strength_mpa']} | "
                f"Min Spec: {material_info['min_thickness_mm']} | "
                f"Bonding: {material_info['bonding_protocol']}",
                small_style,
            )
        )

    # 2. Failure Tree Diagram
    if tree_png_bytes:
        story.append(Paragraph("2. Directed Failure Tree", h2_style))
        img = RLImage(io.BytesIO(tree_png_bytes), width=176 * mm, height=82 * mm, kind="proportional")
        story.append(img)

    # 3. Ranked Root Causes Table
    story.append(Paragraph("3. Ranked Root Causes & Matched Evidence", h2_style))
    rca_data: list[list[Any]] = [
        [
            Paragraph("<b>Rank</b>", small_style),
            Paragraph("<b>Root Cause & Branch</b>", small_style),
            Paragraph("<b>Prob.</b>", small_style),
            Paragraph("<b>Matched Evidence & Mechanism</b>", small_style),
            Paragraph("<b>Source</b>", small_style),
        ]
    ]
    for idx, item in enumerate(ranked_causes, start=1):
        supp_txt = ", ".join(f"{e['signal']} (+{e['delta']})" for e in item["matched_supporting"]) or "Base clinical prior only"
        refu_txt = ", ".join(f"{e['signal']} ({e['delta']})" for e in item["matched_refuting"]) or "None"
        prob_str = "EXCLUDED" if item["hard_excluded"] else f"{item['probability_pct']:.1f}%"
        rca_data.append(
            [
                Paragraph(f"#{idx}", small_style),
                Paragraph(f"<b>{item['cause']}</b><br/><i>{item['branch']}</i>", small_style),
                Paragraph(f"<b>{prob_str}</b><br/>(Score {item['raw_score']:.0f})", small_style),
                Paragraph(
                    f"<b>Support:</b> {supp_txt}<br/><b>Refute:</b> {refu_txt}<br/><i>{item['mechanism']}</i>",
                    small_style,
                ),
                Paragraph(f"<a href='{item['source_url']}' color='#0F766E'>{item['source_id']}</a>", small_style),
            ]
        )

    rca_table = Table(rca_data, colWidths=[12 * mm, 44 * mm, 20 * mm, 82 * mm, 20 * mm], repeatRows=1)
    rca_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F766E")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
            ]
        )
    )
    story.append(rca_table)

    # 4. Prioritized Confirmatory Tests
    story.append(Paragraph("4. Recommended Confirmatory Forensic & Clinical Tests", h2_style))
    if confirmatory_tests:
        for i, t in enumerate(confirmatory_tests, start=1):
            story.append(
                Paragraph(
                    f"{i}. <b>{t['test']}</b> — Targets: <i>{t['target_cause']}</i> "
                    f"({t['probability_pct']}) [<a href='{t['source_url']}' color='#0F766E'>{t['source_id']}</a>]",
                    body_style,
                )
            )
            story.append(Spacer(1, 3))
    else:
        story.append(Paragraph("No active candidate causes remaining to confirm.", body_style))

    # 5. Clinical Disclaimer
    story.append(Spacer(1, 10))
    story.append(
        Paragraph(
            "<i>Note: This forensic decision-support output synthesizes peer-reviewed PubMed Central prosthodontic "
            "literature to rank probable failure mechanisms and guide confirmatory clinical/laboratory diagnostics. "
            "Final diagnosis and retreatment planning remain the responsibility of the treating clinician.</i>",
            small_style,
        )
    )

    doc.build(story)
    buffer.seek(0)
    return buffer.getvalue()
