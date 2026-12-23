"""Seed SQLite database by generating synthetic PDFs, extracting via pdfplumber, and running validation."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Dict

from .db import DB_PATH, SAMPLE_BILLS_DIR, clear_invoices, count_invoices, init_db, save_validated_invoice
from .extractor import extract_invoice_from_pdf
from .generate_samples import generate_all_samples
from .validator import validate_invoice


def write_sample_csv_template(output_dir: Path = SAMPLE_BILLS_DIR) -> Path:
    """Create a ready-to-upload CSV batch template with non-consecutive dates & ADL tick marks."""
    output_dir.mkdir(parents=True, exist_ok=True)
    csv_path = output_dir / "sample_batch_upload.csv"
    fieldnames = [
        "invoice_number",
        "provider_name",
        "provider_type",
        "client_id",
        "client_name",
        "invoice_date",
        "service_date",
        "start_time",
        "end_time",
        "caregiver_name",
        "service_code",
        "service_name",
        "services_ticked",
        "hours",
        "billed_rate",
        "billed_amount",
        "billed_total",
    ]
    rows = [
        {
            "invoice_number": "IP-2026-3001",
            "provider_name": "Neha Sharma (IP)",
            "provider_type": "INDEPENDENT",
            "client_id": "C-106",
            "client_name": "Harold Whitaker",
            "invoice_date": "2026-12-22",
            "service_date": "2026-12-18",
            "start_time": "09:00",
            "end_time": "12:00",
            "caregiver_name": "Neha Sharma",
            "service_code": "PC-100",
            "service_name": "Personal Care",
            "services_ticked": "Bathing, Dressing, Eating",
            "hours": 3.0,
            "billed_rate": 28.50,
            "billed_amount": 85.50,
            "billed_total": 199.50,
        },
        {
            "invoice_number": "IP-2026-3001",
            "provider_name": "Neha Sharma (IP)",
            "provider_type": "INDEPENDENT",
            "client_id": "C-106",
            "client_name": "Harold Whitaker",
            "invoice_date": "2026-12-22",
            "service_date": "2026-12-21",
            "start_time": "10:00",
            "end_time": "14:00",
            "caregiver_name": "Neha Sharma",
            "service_code": "PC-100",
            "service_name": "Personal Care",
            "services_ticked": "Bathing, Toileting, Transferring, Eating",
            "hours": 4.0,
            "billed_rate": 28.50,
            "billed_amount": 114.00,
            "billed_total": 199.50,
        },
    ]
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    return csv_path


def seed_demo_data(db_path: Path = DB_PATH, bills_dir: Path = SAMPLE_BILLS_DIR, reset: bool = False) -> Dict[str, int]:
    """Generate synthetic PDFs and ingest them through the real extraction + validation pipeline."""
    init_db(db_path, seed_refs=True)
    if reset:
        clear_invoices(db_path)

    pdf_paths = generate_all_samples(bills_dir)
    write_sample_csv_template(bills_dir)

    if count_invoices(db_path) > 0 and not reset:
        return {"generated": len(pdf_paths), "ingested": 0, "skipped_existing": 1}

    counts: Dict[str, int] = {"generated": len(pdf_paths), "ingested": 0, "AUTO_APPROVED": 0, "NEEDS_REVIEW": 0, "REJECTED": 0}
    for path in pdf_paths:
        extracted = extract_invoice_from_pdf(path)
        result = validate_invoice(extracted, db_path)
        save_validated_invoice(extracted, result, db_path=db_path, actor="Demo-Seeder")
        counts["ingested"] += 1
        counts[result["status"]] = counts.get(result["status"], 0) + 1
    return counts


if __name__ == "__main__":
    stats = seed_demo_data(reset=True)
    print("Seed completed:", stats)
