"""Payment batch exporter (CSV and Excel formats) for verified database records."""

from __future__ import annotations

import io
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .db import DB_PATH, get_client_profile, get_invoice_detail, get_invoices, get_payee_by_provider


def build_payment_dataframe(invoice_ids: List[int], db_path: Path = DB_PATH) -> pd.DataFrame:
    rows: List[Dict[str, Any]] = []
    batch_date = datetime.now().strftime("%Y-%m-%d")
    for inv_id in invoice_ids:
        detail = get_invoice_detail(inv_id, db_path)
        if not detail:
            continue
        payee = get_payee_by_provider(detail["provider_name"], db_path) or {}
        client = get_client_profile(detail["client_id"], db_path) or {}
        rows.append(
            {
                "Batch_Date": batch_date,
                "Invoice_Number": detail["invoice_number"],
                "Payee_ID": payee.get("payee_id", "MISSING"),
                "Provider_Name": detail["provider_name"],
                "Provider_Type": detail.get("provider_type", "AGENCY"),
                "Tax_ID_Type": payee.get("tax_id_type", ""),
                "Tax_ID_Masked": payee.get("tax_id_masked", ""),
                "W9_Status": payee.get("w9_status", "MISSING"),
                "Payment_Method": payee.get("payment_method", ""),
                "Bank_Name": payee.get("bank_name", ""),
                "Routing_Masked": payee.get("routing_number_masked", ""),
                "Account_Masked": payee.get("account_number_masked", ""),
                "Bank_Status": payee.get("bank_status", "MISSING"),
                "Payment_Terms": payee.get("payment_terms", ""),
                "Client_ID": detail["client_id"],
                "Client_Name": detail["client_name"],
                "Client_SSN_Masked": client.get("beneficiary_ssn_masked", ""),
                "Funding_Program": client.get("funding_program", ""),
                "Service_Period_Start": detail["period_start"],
                "Service_Period_End": detail["period_end"],
                "Total_Hours": round(float(detail["total_hours"]), 2),
                "Billed_Amount": round(float(detail["billed_total"]), 2),
                "Approved_Pay_Amount": round(float(detail["approved_total"]), 2),
                "Variance": round(float(detail["billed_total"]) - float(detail["approved_total"]), 2),
                "Status": detail["status"],
                "Payment_Ref": detail.get("payment_ref") or "",
                "Paid_At": detail.get("paid_at") or "",
                "Reviewed_By": detail.get("reviewed_by") or "Auto-Validator",
            }
        )
    return pd.DataFrame(rows)


def export_csv_bytes(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False).encode("utf-8")


def export_excel_bytes(df: pd.DataFrame, line_rows: List[Dict[str, Any]] | None = None) -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Payment_Batch")
        if line_rows:
            pd.DataFrame(line_rows).to_excel(writer, index=False, sheet_name="Line_Item_Detail")
    return buf.getvalue()


def export_payment_receipt_pdf(invoice_id: int, db_path: Path = DB_PATH) -> bytes:
    """Generate a single-bill Remittance / Payment Advice PDF with masked bank & tax details."""
    detail = get_invoice_detail(invoice_id, db_path)
    if not detail:
        raise ValueError(f"Invoice #{invoice_id} not found.")
    payee = get_payee_by_provider(detail["provider_name"], db_path) or {}
    client = get_client_profile(detail["client_id"], db_path) or {}

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=letter, leftMargin=0.55 * inch, rightMargin=0.55 * inch, topMargin=0.6 * inch, bottomMargin=0.5 * inch)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("RcptTitle", parent=styles["Heading1"], fontSize=15, textColor=colors.HexColor("#1D3B2F"), spaceAfter=4)
    sub_style = ParagraphStyle("RcptSub", parent=styles["Normal"], fontSize=8.5, textColor=colors.HexColor("#4A5568"), spaceAfter=10)

    story = [
        Paragraph("HOME CARE AP — SINGLE PAYMENT ADVICE &amp; RECEIPT", title_style),
        Paragraph("SIMULATED DEMO PAYMENT RECORD (NO REAL FUNDS TRANSFERRED)", sub_style),
    ]

    summary_rows = [
        ["Invoice Number:", detail["invoice_number"], "Status:", detail["status"]],
        ["Payment Reference:", detail.get("payment_ref") or "PENDING", "Paid At:", detail.get("paid_at") or "—"],
        ["Payee / Provider:", detail["provider_name"], "Payee ID:", payee.get("payee_id", "—")],
        [f"Tax ID ({payee.get('tax_id_type', 'SSN/EIN')}):", payee.get("tax_id_masked", "—"), "W-9 Status:", payee.get("w9_status", "—")],
        ["Bank Name:", payee.get("bank_name", "—"), "Payment Method:", payee.get("payment_method", "—")],
        ["Account (Masked):", payee.get("account_number_masked", "—"), "Routing (Masked):", payee.get("routing_number_masked", "—")],
        ["Client:", f"{detail['client_id']} ({detail['client_name']})", "Funding Program:", client.get("funding_program", "—")],
        ["Total Hours:", f"{float(detail['total_hours']):.2f} hrs", "Approved Payout:", f"${float(detail['approved_total']):,.2f}"],
    ]
    st_table = Table(summary_rows, colWidths=[1.4 * inch, 2.3 * inch, 1.4 * inch, 2.2 * inch])
    st_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#EDF2F7")),
                ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#EDF2F7")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E0")),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(st_table)
    story.append(Spacer(1, 0.2 * inch))

    line_data = [["#", "Date", "Code", "ADLs Ticked", "Hours", "Approved Rate", "Approved Amt"]]
    for l in detail["lines"]:
        line_data.append(
            [
                str(l["line_number"]),
                l["service_date"],
                l["service_code"],
                l.get("services_ticked") or "—",
                f"{float(l['hours']):.2f}",
                f"${float(l['approved_rate'] or l['billed_rate']):.2f}",
                f"${float(l['expected_amount']):.2f}",
            ]
        )
    lt = Table(line_data, colWidths=[0.3 * inch, 0.9 * inch, 0.65 * inch, 2.45 * inch, 0.6 * inch, 1.15 * inch, 1.25 * inch])
    lt.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2C5242")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("ALIGN", (-3, 0), (-1, -1), "RIGHT"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#A0AEC0")),
                ("PADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(lt)
    doc.build(story)
    return buf.getvalue()


def get_exportable_invoices(db_path: Path = DB_PATH) -> List[Dict[str, Any]]:
    return get_invoices(["AUTO_APPROVED", "MANUALLY_APPROVED"], db_path)
