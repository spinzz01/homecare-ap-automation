"""Invoice/timesheet extraction for digital PDFs (pdfplumber), CSV/Excel, and optional scanned OCR."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd
import pdfplumber

ADL_NAMES = ["Bathing", "Dressing", "Toileting", "Transferring", "Eating"]
MONEY_RE = re.compile(r"[^\d.\-]")


def _clean_float(value: Any, default: float = 0.0) -> float:
    if value is None:
        return default
    s = str(value).strip()
    if not s:
        return default
    s = MONEY_RE.sub("", s)
    try:
        return float(s)
    except ValueError:
        return default


def _extract_meta_from_tables(tables: List[List[List[Optional[str]]]]) -> Dict[str, str]:
    meta: Dict[str, str] = {}
    key_map = {
        "invoice number": "invoice_number",
        "invoice date": "invoice_date",
        "provider name": "provider_name",
        "provider type": "provider_type",
        "client id": "client_id",
        "client name": "client_name",
        "service period start": "period_start",
        "service period end": "period_end",
        "invoice total": "billed_total",
        "total hours": "total_hours",
    }
    for table in tables:
        for row in table:
            cells = [str(c).strip() if c is not None else "" for c in row]
            for i in range(len(cells) - 1):
                k = cells[i].rstrip(":").strip().lower()
                if k in key_map and cells[i + 1]:
                    meta[key_map[k]] = cells[i + 1]
    return meta


def _parse_adl_tick(cell: str) -> bool:
    c = (cell or "").strip().upper()
    return c in ("[X]", "X", "✓", "✔", "[✓]", "YES", "Y", "TRUE", "1")


def extract_invoice_from_pdf(pdf_path: Path, gemini_api_key: Optional[str] = None) -> Dict[str, Any]:
    """Extract structured invoice header + line items (including 5 ADL tick marks for IP bills)."""
    tables: List[List[List[Optional[str]]]] = []
    full_text_parts: List[str] = []

    with pdfplumber.open(str(pdf_path)) as pdf:
        for page in pdf.pages:
            txt = page.extract_text() or ""
            full_text_parts.append(txt)
            page_tables = page.extract_tables() or []
            tables.extend(page_tables)

    full_text = "\n".join(full_text_parts).strip()

    # Optional Vision OCR fallback for true scanned/image-only PDFs (zero selectable text)
    if not full_text:
        api_key = gemini_api_key or os.getenv("GEMINI_API_KEY", "")
        if api_key:
            return _extract_with_gemini_ocr(pdf_path, api_key)
        raise ValueError(
            "No selectable text found in PDF (appears to be a flat scanned image). "
            "Add a GEMINI_API_KEY in the sidebar to enable Vision OCR, or upload a digital PDF / CSV."
        )

    meta = _extract_meta_from_tables(tables)

    # Fallback regex extraction for metadata if table layout differs
    patterns = {
        "invoice_number": r"Invoice Number:\s*([A-Za-z0-9\-]+)",
        "invoice_date": r"Invoice Date:\s*(\d{4}-\d{2}-\d{2})",
        "provider_type": r"Provider Type:\s*(INDEPENDENT|AGENCY)",
        "client_id": r"Client ID:\s*([A-Za-z0-9\-]+)",
        "period_start": r"Service Period Start:\s*(\d{4}-\d{2}-\d{2})",
        "period_end": r"Service Period End:\s*(\d{4}-\d{2}-\d{2})",
        "billed_total": r"Invoice Total:\s*\$?([\d,]+\.\d{2})",
    }
    for key, pat in patterns.items():
        if key not in meta or not meta[key]:
            m = re.search(pat, full_text, re.IGNORECASE)
            if m:
                meta[key] = m.group(1).strip()

    lines: List[Dict[str, Any]] = []
    for table in tables:
        if not table or len(table) < 2:
            continue
        header = [str(c or "").strip().lower() for c in table[0]]
        is_ip_grid = "bath" in header and "dress" in header and "eat" in header
        is_agency_grid = "service name" in header or ("code" in header and "hours" in header and not is_ip_grid)

        if not (is_ip_grid or is_agency_grid):
            continue

        for row in table[1:]:
            cells = [str(c or "").replace("\n", " ").strip() for c in row]
            if not any(cells) or not cells[0].isdigit():
                continue

            if is_ip_grid and len(cells) >= 13:
                time_raw = cells[2]
                start_t, end_t = "", ""
                if "-" in time_raw:
                    parts = time_raw.split("-", 1)
                    start_t, end_t = parts[0].strip(), parts[1].strip()
                ticked = [ADL_NAMES[i] for i in range(5) if _parse_adl_tick(cells[5 + i])]
                lines.append(
                    {
                        "line_number": int(cells[0]),
                        "service_date": cells[1],
                        "start_time": start_t,
                        "end_time": end_t,
                        "caregiver_name": cells[3],
                        "service_code": cells[4].upper(),
                        "service_name": "",
                        "services_ticked": ", ".join(ticked),
                        "hours": _clean_float(cells[10]),
                        "billed_rate": _clean_float(cells[11]),
                        "billed_amount": _clean_float(cells[12]),
                    }
                )
            elif is_agency_grid and len(cells) >= 9:
                time_raw = cells[2]
                start_t, end_t = "", ""
                if "-" in time_raw:
                    parts = time_raw.split("-", 1)
                    start_t, end_t = parts[0].strip(), parts[1].strip()
                lines.append(
                    {
                        "line_number": int(cells[0]),
                        "service_date": cells[1],
                        "start_time": start_t,
                        "end_time": end_t,
                        "caregiver_name": cells[3],
                        "service_code": cells[4].upper(),
                        "service_name": cells[5],
                        "services_ticked": "",
                        "hours": _clean_float(cells[6]),
                        "billed_rate": _clean_float(cells[7]),
                        "billed_amount": _clean_float(cells[8]),
                    }
                )

    if not lines:
        raise ValueError(
            f"Could not extract service line items from '{pdf_path.name}'. "
            "Check the PDF table format or use the CSV/Excel upload template."
        )

    billed_total = _clean_float(meta.get("billed_total"), sum(l["billed_amount"] for l in lines))
    provider_type = meta.get("provider_type", "INDEPENDENT" if any(l["services_ticked"] for l in lines) else "AGENCY").upper()
    dates = sorted(l["service_date"] for l in lines if l.get("service_date"))

    return {
        "invoice_number": meta.get("invoice_number", pdf_path.stem),
        "provider_name": meta.get("provider_name", "Unknown Provider"),
        "provider_type": provider_type,
        "client_id": meta.get("client_id", "UNKNOWN"),
        "client_name": meta.get("client_name", "Unknown Client"),
        "invoice_date": meta.get("invoice_date", dates[-1] if dates else ""),
        "period_start": meta.get("period_start", dates[0] if dates else ""),
        "period_end": meta.get("period_end", dates[-1] if dates else ""),
        "billed_total": billed_total,
        "source_file": pdf_path.name,
        "file_path": str(pdf_path),
        "extraction_method": "pdfplumber",
        "lines": lines,
    }


def _extract_with_gemini_ocr(pdf_path: Path, api_key: str) -> Dict[str, Any]:
    """Placeholder hook for Vision OCR on flat scanned PDFs/images when GEMINI_API_KEY is supplied."""
    raise RuntimeError(
        "Gemini Vision OCR hook is configured (key detected), "
        "install 'google-genai' and wire your preferred Gemini model to parse flat scanned images. "
        "For this offline MVP, digital/vector PDFs and scanned-style sample IP timesheets work out of the box."
    )


def extract_invoices_from_table_file(file_path: Path) -> List[Dict[str, Any]]:
    """Extract one or more invoices from a CSV or Excel batch upload."""
    if file_path.suffix.lower() in (".xlsx", ".xls"):
        df = pd.read_excel(file_path)
    else:
        df = pd.read_csv(file_path)

    df.columns = [str(c).strip().lower().replace(" ", "_") for c in df.columns]
    required = {"invoice_number", "provider_name", "client_id", "service_date", "service_code", "hours", "billed_rate"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Missing required column(s): {', '.join(sorted(missing))}")

    invoices: List[Dict[str, Any]] = []
    for inv_num, group in df.groupby("invoice_number", sort=False):
        first = group.iloc[0]
        lines = []
        for idx, (_, row) in enumerate(group.iterrows(), start=1):
            hrs = _clean_float(row.get("hours"))
            rate = _clean_float(row.get("billed_rate"))
            amt = _clean_float(row.get("billed_amount"), round(hrs * rate, 2))
            lines.append(
                {
                    "line_number": idx,
                    "service_date": str(row.get("service_date", "")).strip()[:10],
                    "start_time": str(row.get("start_time", "") if pd.notna(row.get("start_time")) else "").strip(),
                    "end_time": str(row.get("end_time", "") if pd.notna(row.get("end_time")) else "").strip(),
                    "caregiver_name": str(row.get("caregiver_name", "") if pd.notna(row.get("caregiver_name")) else "").strip(),
                    "service_code": str(row.get("service_code", "")).strip().upper(),
                    "service_name": str(row.get("service_name", "") if pd.notna(row.get("service_name")) else "").strip(),
                    "services_ticked": str(row.get("services_ticked", "") if pd.notna(row.get("services_ticked")) else "").strip(),
                    "hours": hrs,
                    "billed_rate": rate,
                    "billed_amount": amt,
                }
            )
        dates = sorted(l["service_date"] for l in lines if l["service_date"])
        billed_total = _clean_float(first.get("billed_total"), sum(l["billed_amount"] for l in lines))
        invoices.append(
            {
                "invoice_number": str(inv_num).strip(),
                "provider_name": str(first.get("provider_name", "Unknown")).strip(),
                "provider_type": str(first.get("provider_type", "INDEPENDENT") if pd.notna(first.get("provider_type")) else "INDEPENDENT").strip().upper(),
                "client_id": str(first.get("client_id", "")).strip().upper(),
                "client_name": str(first.get("client_name", first.get("client_id", ""))).strip(),
                "invoice_date": str(first.get("invoice_date", dates[-1] if dates else "")).strip()[:10],
                "period_start": dates[0] if dates else "",
                "period_end": dates[-1] if dates else "",
                "billed_total": billed_total,
                "source_file": file_path.name,
                "file_path": str(file_path),
                "extraction_method": "spreadsheet",
                "lines": lines,
            }
        )
    return invoices
