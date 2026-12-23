"""Generate realistic synthetic Home Care invoices & scanned-style Independent Provider ADL timesheets."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from .db import SAMPLE_BILLS_DIR

# The 5 basic ADL (Activities of Daily Living) services for Home Care
BASIC_ADLS = ["Bathing", "Dressing", "Toileting", "Transferring", "Eating"]

# 10 synthetic bills with NON-CONSECUTIVE service dates & mix of Independent Providers + Agencies
SAMPLE_INVOICES: List[Dict[str, Any]] = [
    # --- CLEAN AUTO_APPROVED (5 bills) ---
    {
        "invoice_number": "IP-2026-2001",
        "provider_name": "Maria Santos (IP)",
        "provider_type": "INDEPENDENT",
        "client_id": "C-101",
        "client_name": "Margaret Ellis",
        "invoice_date": "2026-12-15",
        "period_start": "2026-12-02",
        "period_end": "2026-12-12",
        "billed_total": 342.00,
        "lines": [
            {
                "line_number": 1,
                "service_date": "2026-12-02",
                "start_time": "08:00",
                "end_time": "12:00",
                "caregiver_name": "Maria Santos",
                "service_code": "PC-100",
                "service_name": "Personal Care",
                "adls": ["Bathing", "Dressing", "Eating"],
                "hours": 4.0,
                "billed_rate": 28.50,
                "billed_amount": 114.00,
            },
            {
                "line_number": 2,
                "service_date": "2026-12-07",
                "start_time": "09:00",
                "end_time": "13:00",
                "caregiver_name": "Maria Santos",
                "service_code": "PC-100",
                "service_name": "Personal Care",
                "adls": ["Bathing", "Toileting", "Transferring"],
                "hours": 4.0,
                "billed_rate": 28.50,
                "billed_amount": 114.00,
            },
            {
                "line_number": 3,
                "service_date": "2026-12-12",
                "start_time": "10:00",
                "end_time": "14:00",
                "caregiver_name": "Maria Santos",
                "service_code": "PC-100",
                "service_name": "Personal Care",
                "adls": ["Dressing", "Transferring", "Eating"],
                "hours": 4.0,
                "billed_rate": 28.50,
                "billed_amount": 114.00,
            },
        ],
    },
    {
        "invoice_number": "IP-2026-2002",
        "provider_name": "David Kim (IP)",
        "provider_type": "INDEPENDENT",
        "client_id": "C-102",
        "client_name": "Arthur Pendelton",
        "invoice_date": "2026-12-14",
        "period_start": "2026-12-01",
        "period_end": "2026-12-10",
        "billed_total": 427.50,
        "lines": [
            {
                "line_number": 1,
                "service_date": "2026-12-01",
                "start_time": "08:00",
                "end_time": "12:00",
                "caregiver_name": "David Kim",
                "service_code": "PC-100",
                "service_name": "Personal Care",
                "adls": ["Bathing", "Dressing", "Toileting", "Transferring", "Eating"],
                "hours": 4.0,
                "billed_rate": 28.50,
                "billed_amount": 114.00,
            },
            {
                "line_number": 2,
                "service_date": "2026-12-03",
                "start_time": "09:00",
                "end_time": "14:00",
                "caregiver_name": "David Kim",
                "service_code": "PC-OT",
                "service_name": "Personal Care (Weekend/OT)",
                "adls": ["Bathing", "Transferring", "Eating"],
                "hours": 5.0,
                "billed_rate": 42.75,
                "billed_amount": 213.75,
            },
            {
                "line_number": 3,
                "service_date": "2026-12-10",
                "start_time": "13:00",
                "end_time": "16:30",
                "caregiver_name": "David Kim",
                "service_code": "PC-100",
                "service_name": "Personal Care",
                "adls": ["Dressing", "Toileting", "Eating"],
                "hours": 3.5,
                "billed_rate": 28.50,
                "billed_amount": 99.75,
            },
        ],
    },
    {
        "invoice_number": "INV-2026-1001",
        "provider_name": "CareFirst Home Health",
        "provider_type": "AGENCY",
        "client_id": "C-103",
        "client_name": "Eleanor Vance",
        "invoice_date": "2026-12-16",
        "period_start": "2026-12-02",
        "period_end": "2026-12-14",
        "billed_total": 330.00,
        "lines": [
            {
                "line_number": 1,
                "service_date": "2026-12-02",
                "start_time": "10:00",
                "end_time": "14:00",
                "caregiver_name": "Linda Gomez",
                "service_code": "CC-200",
                "service_name": "Companion Care",
                "adls": [],
                "hours": 4.0,
                "billed_rate": 24.00,
                "billed_amount": 96.00,
            },
            {
                "line_number": 2,
                "service_date": "2026-12-08",
                "start_time": "09:00",
                "end_time": "15:00",
                "caregiver_name": "Linda Gomez",
                "service_code": "RC-300",
                "service_name": "Respite Care",
                "adls": [],
                "hours": 6.0,
                "billed_rate": 31.00,
                "billed_amount": 186.00,
            },
            {
                "line_number": 3,
                "service_date": "2026-12-14",
                "start_time": "12:00",
                "end_time": "14:00",
                "caregiver_name": "Mark Taylor",
                "service_code": "CC-200",
                "service_name": "Companion Care",
                "adls": [],
                "hours": 2.0,
                "billed_rate": 24.00,
                "billed_amount": 48.00,
            },
        ],
    },
    {
        "invoice_number": "INV-2026-1002",
        "provider_name": "Harmony Care Services",
        "provider_type": "AGENCY",
        "client_id": "C-104",
        "client_name": "Robert Chen",
        "invoice_date": "2026-12-18",
        "period_start": "2026-12-03",
        "period_end": "2026-12-15",
        "billed_total": 548.00,
        "lines": [
            {
                "line_number": 1,
                "service_date": "2026-12-03",
                "start_time": "11:00",
                "end_time": "15:00",
                "caregiver_name": "Dr. Anita Patel",
                "service_code": "PT-500",
                "service_name": "Physical Therapy Support",
                "adls": [],
                "hours": 4.0,
                "billed_rate": 72.00,
                "billed_amount": 288.00,
            },
            {
                "line_number": 2,
                "service_date": "2026-12-15",
                "start_time": "08:00",
                "end_time": "12:00",
                "caregiver_name": "Rachel Adams RN",
                "service_code": "SN-400",
                "service_name": "Skilled Nursing (RN)",
                "adls": [],
                "hours": 4.0,
                "billed_rate": 65.00,
                "billed_amount": 260.00,
            },
        ],
    },
    {
        "invoice_number": "IP-2026-2003",
        "provider_name": "Priya Nair (IP)",
        "provider_type": "INDEPENDENT",
        "client_id": "C-106",
        "client_name": "Harold Whitaker",
        "invoice_date": "2026-12-19",
        "period_start": "2026-12-02",
        "period_end": "2026-12-16",
        "billed_total": 405.00,
        "lines": [
            {
                "line_number": 1,
                "service_date": "2026-12-02",
                "start_time": "09:00",
                "end_time": "13:00",
                "caregiver_name": "Priya Nair",
                "service_code": "PC-100",
                "service_name": "Personal Care",
                "adls": ["Bathing", "Dressing", "Transferring"],
                "hours": 4.0,
                "billed_rate": 28.50,
                "billed_amount": 114.00,
            },
            {
                "line_number": 2,
                "service_date": "2026-12-06",
                "start_time": "10:00",
                "end_time": "14:00",
                "caregiver_name": "Priya Nair",
                "service_code": "PC-OT",
                "service_name": "Personal Care (Weekend/OT)",
                "adls": ["Bathing", "Dressing", "Toileting", "Eating"],
                "hours": 4.0,
                "billed_rate": 42.75,
                "billed_amount": 171.00,
            },
            {
                "line_number": 3,
                "service_date": "2026-12-16",
                "start_time": "13:00",
                "end_time": "18:00",
                "caregiver_name": "Priya Nair",
                "service_code": "CC-200",
                "service_name": "Companion Care",
                "adls": ["Eating"],
                "hours": 5.0,
                "billed_rate": 24.00,
                "billed_amount": 120.00,
            },
        ],
    },
    # --- FLAGGED: NEEDS_REVIEW (3 bills) ---
    {
        "invoice_number": "IP-2026-2004",
        "provider_name": "Carlos Rivera (IP)",
        "provider_type": "INDEPENDENT",
        "client_id": "C-104",
        "client_name": "Robert Chen",
        "invoice_date": "2026-12-17",
        "period_start": "2026-12-04",
        "period_end": "2026-12-11",
        "billed_total": 280.00,
        "lines": [
            {
                "line_number": 1,
                "service_date": "2026-12-04",
                "start_time": "08:00",
                "end_time": "12:00",
                "caregiver_name": "Carlos Rivera",
                "service_code": "PC-100",
                "service_name": "Personal Care",
                "adls": ["Bathing", "Dressing", "Transferring"],
                "hours": 4.0,
                "billed_rate": 35.00,  # ERROR: Approved rate is $28.50/hr
                "billed_amount": 140.00,
            },
            {
                "line_number": 2,
                "service_date": "2026-12-11",
                "start_time": "08:00",
                "end_time": "12:00",
                "caregiver_name": "Carlos Rivera",
                "service_code": "PC-100",
                "service_name": "Personal Care",
                "adls": ["Bathing", "Toileting", "Eating"],
                "hours": 4.0,
                "billed_rate": 35.00,  # ERROR: Approved rate is $28.50/hr
                "billed_amount": 140.00,
            },
        ],
    },
    {
        "invoice_number": "IP-2026-2005",
        "provider_name": "Hannah Brooks (IP)",
        "provider_type": "INDEPENDENT",
        "client_id": "C-101",
        "client_name": "Margaret Ellis",
        "invoice_date": "2026-12-20",
        "period_start": "2026-12-14",
        "period_end": "2026-12-19",
        "billed_total": 268.50,  # ERROR: Line sum is $258.50 ($10 footing mismatch) & approved sum is $238.50
        "lines": [
            {
                "line_number": 1,
                "service_date": "2026-12-14",
                "start_time": "08:00",
                "end_time": "13:00",
                "caregiver_name": "Hannah Brooks",
                "service_code": "PC-100",
                "service_name": "Personal Care",
                "adls": [],  # ERROR: Missing ADL tick marks on IP personal care shift
                "hours": 5.0,
                "billed_rate": 28.50,
                "billed_amount": 162.50,  # ERROR: Should be $142.50 ($20 math error)
            },
            {
                "line_number": 2,
                "service_date": "2026-12-19",
                "start_time": "10:00",
                "end_time": "14:00",
                "caregiver_name": "Hannah Brooks",
                "service_code": "CC-200",
                "service_name": "Companion Care",
                "adls": ["Eating"],
                "hours": 4.0,
                "billed_rate": 24.00,
                "billed_amount": 96.00,
            },
        ],
    },
    {
        "invoice_number": "IP-2026-2001-R",
        "provider_name": "Maria Santos (IP)",
        "provider_type": "INDEPENDENT",
        "client_id": "C-101",
        "client_name": "Margaret Ellis",
        "invoice_date": "2026-12-21",
        "period_start": "2026-12-02",
        "period_end": "2026-12-07",
        "billed_total": 228.00,
        "lines": [
            {
                "line_number": 1,
                "service_date": "2026-12-02",  # ERROR: Near-duplicate of IP-2026-2001 line 1
                "start_time": "14:00",
                "end_time": "18:00",
                "caregiver_name": "Maria Santos",
                "service_code": "PC-100",
                "service_name": "Personal Care",
                "adls": ["Bathing", "Dressing", "Eating"],
                "hours": 4.0,
                "billed_rate": 28.50,
                "billed_amount": 114.00,
            },
            {
                "line_number": 2,
                "service_date": "2026-12-07",  # ERROR: Near-duplicate of IP-2026-2001 line 2
                "start_time": "14:00",
                "end_time": "18:00",
                "caregiver_name": "Maria Santos",
                "service_code": "PC-100",
                "service_name": "Personal Care",
                "adls": ["Bathing", "Toileting", "Transferring"],
                "hours": 4.0,
                "billed_rate": 28.50,
                "billed_amount": 114.00,
            },
        ],
    },
    # --- BLOCKED: REJECTED (2 bills) ---
    {
        "invoice_number": "IP-2026-2006",
        "provider_name": "David Kim (IP)",
        "provider_type": "INDEPENDENT",
        "client_id": "C-102",
        "client_name": "Arthur Pendelton",
        "invoice_date": "2026-12-18",
        "period_start": "2026-12-02",
        "period_end": "2026-12-06",
        "billed_total": 598.50,  # Week of Nov 30 already has 9 hrs (IP-2026-2002) + 18 hrs = 27 > 25 cap
        "lines": [
            {
                "line_number": 1,
                "service_date": "2026-12-02",
                "start_time": "08:00",
                "end_time": "14:00",
                "caregiver_name": "David Kim",
                "service_code": "PC-100",
                "service_name": "Personal Care",
                "adls": ["Bathing", "Dressing", "Toileting", "Transferring"],
                "hours": 6.0,
                "billed_rate": 28.50,
                "billed_amount": 171.00,
            },
            {
                "line_number": 2,
                "service_date": "2026-12-04",
                "start_time": "09:00",
                "end_time": "15:00",
                "caregiver_name": "David Kim",
                "service_code": "PC-100",
                "service_name": "Personal Care",
                "adls": ["Bathing", "Transferring", "Eating"],
                "hours": 6.0,
                "billed_rate": 28.50,
                "billed_amount": 171.00,
            },
            {
                "line_number": 3,
                "service_date": "2026-12-06",
                "start_time": "10:00",
                "end_time": "16:00",
                "caregiver_name": "David Kim",
                "service_code": "PC-OT",
                "service_name": "Personal Care (Weekend/OT)",
                "adls": ["Bathing", "Dressing", "Eating"],
                "hours": 6.0,
                "billed_rate": 42.75,
                "billed_amount": 256.50,
            },
        ],
    },
    {
        "invoice_number": "INV-2026-1003",
        "provider_name": "GoldenAge Home Support",
        "provider_type": "AGENCY",
        "client_id": "C-105",
        "client_name": "Dorothy Morales",
        "invoice_date": "2026-12-19",
        "period_start": "2026-12-04",
        "period_end": "2026-12-11",
        "billed_total": 318.00,  # ERROR: Auth expired 2026-11-30 + overlapping shift on 2026-12-11
        "lines": [
            {
                "line_number": 1,
                "service_date": "2026-12-04",
                "start_time": "09:00",
                "end_time": "13:00",
                "caregiver_name": "Sarah Jenkins",
                "service_code": "CC-200",
                "service_name": "Companion Care",
                "adls": [],
                "hours": 4.0,
                "billed_rate": 24.00,
                "billed_amount": 96.00,
            },
            {
                "line_number": 2,
                "service_date": "2026-12-11",
                "start_time": "08:00",
                "end_time": "12:00",
                "caregiver_name": "Sarah Jenkins",
                "service_code": "PC-100",
                "service_name": "Personal Care",
                "adls": ["Bathing", "Dressing"],
                "hours": 4.0,
                "billed_rate": 28.50,
                "billed_amount": 114.00,
            },
            {
                "line_number": 3,
                "service_date": "2026-12-11",
                "start_time": "10:00",  # ERROR: Overlaps with 08:00-12:00
                "end_time": "14:00",
                "caregiver_name": "Sarah Jenkins",
                "service_code": "PC-100",
                "service_name": "Personal Care",
                "adls": ["Transferring", "Eating"],
                "hours": 4.0,
                "billed_rate": 28.50,
                "billed_amount": 108.00,  # Slight extra math error ($114 expected)
            },
        ],
    },
]


def _draw_ip_page_bg(canvas: Any, doc: Any) -> None:
    """Give Independent Provider PDFs a subtle scanned-form appearance."""
    canvas.saveState()
    canvas.setFillColor(colors.HexColor("#FAF9F5"))
    canvas.rect(0, 0, letter[0], letter[1], stroke=0, fill=1)
    canvas.setStrokeColor(colors.HexColor("#D6D3CB"))
    canvas.setLineWidth(1.2)
    canvas.rect(24, 24, letter[0] - 48, letter[1] - 48, stroke=1, fill=0)
    canvas.setFillColor(colors.HexColor("#8B867A"))
    canvas.setFont("Helvetica-Bold", 7)
    canvas.drawRightString(letter[0] - 32, letter[1] - 34, "SCANNED COPY - INDEPENDENT PROVIDER TIMESHEET")
    canvas.restoreState()


def _format_adl_cells(ticked: List[str]) -> List[str]:
    tick_set = {t.strip().lower() for t in ticked}
    return ["[X]" if adl.lower() in tick_set else "[ ]" for adl in BASIC_ADLS]


def render_invoice_pdf(inv: Dict[str, Any], out_path: Path) -> Path:
    """Render a realistic home care PDF bill (scanned-style IP form or Agency invoice)."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    is_ip = inv["provider_type"] == "INDEPENDENT"

    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=letter,
        leftMargin=0.45 * inch,
        rightMargin=0.45 * inch,
        topMargin=0.6 * inch,
        bottomMargin=0.5 * inch,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "TitleCustom",
        parent=styles["Heading1"],
        fontSize=15,
        textColor=colors.HexColor("#1B365D") if not is_ip else colors.HexColor("#2C3E35"),
        spaceAfter=4,
    )
    sub_style = ParagraphStyle(
        "SubCustom",
        parent=styles["Normal"],
        fontSize=8.5,
        textColor=colors.HexColor("#4A5568"),
        spaceAfter=8,
    )
    small_style = ParagraphStyle(
        "SmallCustom",
        parent=styles["Normal"],
        fontSize=8,
        textColor=colors.HexColor("#333333"),
    )

    story: List[Any] = []
    if is_ip:
        story.append(Paragraph("INDEPENDENT PROVIDER SERVICE BILL &amp; ADL TIMESHEET", title_style))
        story.append(
            Paragraph(
                "Basic Home Care Services Checklist: Bathing (B) · Dressing (D) · Toileting (T) · Transferring (Tr) · Eating (E)",
                sub_style,
            )
        )
    else:
        story.append(Paragraph(f"{inv['provider_name'].upper()} — INVOICE", title_style))
        story.append(Paragraph("Home Care Agency Accounts Payable Billing Statement", sub_style))

    # Clean key-value metadata table (easy for pdfplumber & humans)
    meta_rows = [
        ["Invoice Number:", inv["invoice_number"], "Invoice Date:", inv["invoice_date"]],
        ["Provider Name:", inv["provider_name"], "Provider Type:", inv["provider_type"]],
        ["Client ID:", inv["client_id"], "Client Name:", inv["client_name"]],
        ["Service Period Start:", inv["period_start"], "Service Period End:", inv["period_end"]],
    ]
    meta_table = Table(meta_rows, colWidths=[1.45 * inch, 2.25 * inch, 1.35 * inch, 2.45 * inch])
    meta_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#EDF2F7")),
                ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#EDF2F7")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E0")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(meta_table)
    story.append(Spacer(1, 0.2 * inch))

    # Service Line Items + ADL Checkmarks Grid (for IP bills) or clean service table (for Agency)
    if is_ip:
        header = [
            "#",
            "Date",
            "Time",
            "Caregiver",
            "Code",
            "Bath",
            "Dress",
            "Toil",
            "Trans",
            "Eat",
            "Hours",
            "Rate",
            "Amount",
        ]
        table_data = [header]
        for line in inv["lines"]:
            ticks = _format_adl_cells(line.get("adls", []))
            table_data.append(
                [
                    str(line["line_number"]),
                    line["service_date"],
                    f"{line['start_time']}-{line['end_time']}",
                    line["caregiver_name"],
                    line["service_code"],
                    *ticks,
                    f"{line['hours']:.2f}",
                    f"${line['billed_rate']:.2f}",
                    f"${line['billed_amount']:.2f}",
                ]
            )
        col_widths = [
            0.25 * inch,
            0.78 * inch,
            0.78 * inch,
            0.95 * inch,
            0.55 * inch,
            0.40 * inch,
            0.42 * inch,
            0.38 * inch,
            0.42 * inch,
            0.36 * inch,
            0.52 * inch,
            0.60 * inch,
            0.72 * inch,
        ]
        header_bg = colors.HexColor("#2C5242")
    else:
        header = ["#", "Date", "Time", "Caregiver", "Code", "Service Name", "Hours", "Rate", "Amount"]
        table_data = [header]
        for line in inv["lines"]:
            table_data.append(
                [
                    str(line["line_number"]),
                    line["service_date"],
                    f"{line['start_time']}-{line['end_time']}",
                    line["caregiver_name"],
                    line["service_code"],
                    line["service_name"],
                    f"{line['hours']:.2f}",
                    f"${line['billed_rate']:.2f}",
                    f"${line['billed_amount']:.2f}",
                ]
            )
        col_widths = [
            0.30 * inch,
            0.85 * inch,
            0.88 * inch,
            1.15 * inch,
            0.60 * inch,
            1.80 * inch,
            0.55 * inch,
            0.65 * inch,
            0.75 * inch,
        ]
        header_bg = colors.HexColor("#1B365D")

    line_table = Table(table_data, colWidths=col_widths, repeatRows=1)
    line_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), header_bg),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                ("ALIGN", (0, 0), (0, -1), "CENTER"),
                ("ALIGN", (-3, 0), (-1, -1), "RIGHT"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#A0AEC0")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F7FAFC")]),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("PADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    if is_ip:
        line_table.setStyle(TableStyle([("ALIGN", (5, 0), (9, -1), "CENTER")]))

    story.append(line_table)
    story.append(Spacer(1, 0.2 * inch))

    total_hrs = sum(l["hours"] for l in inv["lines"])
    totals_data = [
        ["Total Hours:", f"{total_hrs:.2f}", "Invoice Total:", f"${inv['billed_total']:.2f}"],
    ]
    totals_table = Table(totals_data, colWidths=[1.3 * inch, 1.0 * inch, 1.3 * inch, 1.2 * inch], hAlign="RIGHT")
    totals_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#EBF8FF") if not is_ip else colors.HexColor("#EDF7F1")),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9.5),
                ("ALIGN", (1, 0), (1, 0), "RIGHT"),
                ("ALIGN", (3, 0), (3, 0), "RIGHT"),
                ("GRID", (0, 0), (-1, -1), 0.8, header_bg),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(totals_table)
    story.append(Spacer(1, 0.3 * inch))

    if is_ip:
        story.append(
            Paragraph(
                "<b>Tick-Mark Legend:</b> [X] = Service Provided &amp; Verified &nbsp;&nbsp;|&nbsp;&nbsp; [ ] = Not Provided on Visit. "
                "Note: Non-consecutive service dates are logged individually above.",
                small_style,
            )
        )
        story.append(Spacer(1, 0.25 * inch))
        sig_table = Table(
            [
                [f"Provider Signature:  {inv['provider_name']}", f"Client Initials:  {inv['client_name'][:1]}."],
                ["________________________________________", "_____________________"],
                [f"Date Signed:  {inv['invoice_date']}", "Payment Terms: Net 15"],
            ],
            colWidths=[4.3 * inch, 3.0 * inch],
        )
        sig_table.setStyle(
            TableStyle(
                [
                    ("FONTSIZE", (0, 0), (-1, -1), 8.2),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(sig_table)
        doc.build(story, onFirstPage=_draw_ip_page_bg, onLaterPages=_draw_ip_page_bg)
    else:
        story.append(
            Paragraph(
                "Payment Terms: Net 30 &nbsp;|&nbsp; Please remit with invoice number referenced. "
                "Synthetic demo document generated for AP automation testing.",
                small_style,
            )
        )
        doc.build(story)

    return out_path


def generate_all_samples(output_dir: Path = SAMPLE_BILLS_DIR) -> List[Path]:
    """Generate all synthetic sample PDFs and return their file paths."""
    output_dir.mkdir(parents=True, exist_ok=True)
    paths: List[Path] = []
    for inv in SAMPLE_INVOICES:
        out_path = output_dir / f"{inv['invoice_number']}.pdf"
        render_invoice_pdf(inv, out_path)
        paths.append(out_path)
    return paths


if __name__ == "__main__":
    generated = generate_all_samples()
    print(f"Generated {len(generated)} synthetic home care PDFs in {SAMPLE_BILLS_DIR}")
