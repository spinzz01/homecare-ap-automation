"""SQLite database layer for Home Care AP Automation."""

from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
SAMPLE_BILLS_DIR = DATA_DIR / "sample_bills"
DB_PATH = DATA_DIR / "homecare_ap.db"

DEFAULT_RATE_CARDS: List[Dict[str, Any]] = [
    {
        "service_code": "PC-100",
        "service_name": "Personal Care",
        "approved_rate": 28.50,
        "unit": "hour",
        "effective_from": "2026-01-01",
        "effective_to": "2026-12-31",
        "notes": "Standard ADL assistance (weekday)",
    },
    {
        "service_code": "PC-OT",
        "service_name": "Personal Care (Weekend/OT)",
        "approved_rate": 42.75,
        "unit": "hour",
        "effective_from": "2026-01-01",
        "effective_to": "2026-12-31",
        "notes": "1.5x overtime or weekend personal care rate",
    },
    {
        "service_code": "CC-200",
        "service_name": "Companion Care",
        "approved_rate": 24.00,
        "unit": "hour",
        "effective_from": "2026-01-01",
        "effective_to": "2026-12-31",
        "notes": "Non-medical companionship and meal prep",
    },
    {
        "service_code": "RC-300",
        "service_name": "Respite Care",
        "approved_rate": 31.00,
        "unit": "hour",
        "effective_from": "2026-01-01",
        "effective_to": "2026-12-31",
        "notes": "Short-term relief care for primary caregivers",
    },
    {
        "service_code": "SN-400",
        "service_name": "Skilled Nursing (RN)",
        "approved_rate": 65.00,
        "unit": "hour",
        "effective_from": "2026-01-01",
        "effective_to": "2026-12-31",
        "notes": "Licensed RN visits, wound care, vitals",
    },
    {
        "service_code": "PT-500",
        "service_name": "Physical Therapy Support",
        "approved_rate": 72.00,
        "unit": "hour",
        "effective_from": "2026-01-01",
        "effective_to": "2026-12-31",
        "notes": "In-home mobility and rehabilitation therapy",
    },
]

DEFAULT_AUTHORIZATIONS: List[Dict[str, Any]] = [
    {
        "auth_id": "AUTH-2026-0101",
        "client_id": "C-101",
        "client_name": "Margaret Ellis",
        "max_weekly_hours": 30.0,
        "valid_from": "2026-01-01",
        "valid_to": "2026-12-31",
        "approved_services": "PC-100,PC-OT,CC-200,RC-300",
        "status": "ACTIVE",
    },
    {
        "auth_id": "AUTH-2026-0102",
        "client_id": "C-102",
        "client_name": "Arthur Pendelton",
        "max_weekly_hours": 25.0,
        "valid_from": "2026-01-01",
        "valid_to": "2026-12-31",
        "approved_services": "PC-100,PC-OT,SN-400",
        "status": "ACTIVE",
    },
    {
        "auth_id": "AUTH-2026-0103",
        "client_id": "C-103",
        "client_name": "Eleanor Vance",
        "max_weekly_hours": 18.0,
        "valid_from": "2026-01-01",
        "valid_to": "2026-12-31",
        "approved_services": "CC-200,RC-300",
        "status": "ACTIVE",
    },
    {
        "auth_id": "AUTH-2026-0104",
        "client_id": "C-104",
        "client_name": "Robert Chen",
        "max_weekly_hours": 24.0,
        "valid_from": "2026-01-01",
        "valid_to": "2026-12-31",
        "approved_services": "PC-100,PT-500,SN-400",
        "status": "ACTIVE",
    },
    {
        "auth_id": "AUTH-2026-0105",
        "client_id": "C-105",
        "client_name": "Dorothy Morales",
        "max_weekly_hours": 20.0,
        "valid_from": "2026-01-01",
        "valid_to": "2026-11-30",
        "approved_services": "PC-100,CC-200",
        "status": "EXPIRED",
    },
    {
        "auth_id": "AUTH-2026-0106",
        "client_id": "C-106",
        "client_name": "Harold Whitaker",
        "max_weekly_hours": 22.0,
        "valid_from": "2026-01-01",
        "valid_to": "2026-12-31",
        "approved_services": "PC-100,PC-OT,PT-500,CC-200",
        "status": "ACTIVE",
    },
]


DEFAULT_PAYEE_PROFILES: List[Dict[str, Any]] = [
    {
        "payee_id": "PAY-IP-201",
        "provider_name": "Maria Santos (IP)",
        "provider_type": "INDEPENDENT",
        "legal_name": "Maria L. Santos",
        "tax_id_type": "SSN",
        "tax_id_masked": "XXX-XX-4821",
        "w9_status": "VERIFIED",
        "payment_method": "DIRECT_DEPOSIT",
        "bank_name": "Metro Community Bank",
        "routing_number_masked": "XXXXX0112",
        "account_number_masked": "XXXXXX7392",
        "account_type": "Checking",
        "payout_email": "maria.santos@example.com",
        "payment_terms": "Net 15",
        "linked_client_ids": "C-101",
        "bank_status": "VERIFIED",
        "sync_source": "Synced Payee Master",
    },
    {
        "payee_id": "PAY-IP-202",
        "provider_name": "David Kim (IP)",
        "provider_type": "INDEPENDENT",
        "legal_name": "David J. Kim",
        "tax_id_type": "SSN",
        "tax_id_masked": "XXX-XX-3109",
        "w9_status": "VERIFIED",
        "payment_method": "DIRECT_DEPOSIT",
        "bank_name": "First Horizon Credit Union",
        "routing_number_masked": "XXXXX0248",
        "account_number_masked": "XXXXXX5104",
        "account_type": "Checking",
        "payout_email": "david.kim@example.com",
        "payment_terms": "Net 15",
        "linked_client_ids": "C-102",
        "bank_status": "VERIFIED",
        "sync_source": "Synced Payee Master",
    },
    {
        "payee_id": "PAY-IP-203",
        "provider_name": "Priya Nair (IP)",
        "provider_type": "INDEPENDENT",
        "legal_name": "Priya S. Nair",
        "tax_id_type": "SSN",
        "tax_id_masked": "XXX-XX-6543",
        "w9_status": "VERIFIED",
        "payment_method": "ACH",
        "bank_name": "Harbor National Bank",
        "routing_number_masked": "XXXXX0389",
        "account_number_masked": "XXXXXX8821",
        "account_type": "Savings",
        "payout_email": "priya.nair@example.com",
        "payment_terms": "Net 15",
        "linked_client_ids": "C-106",
        "bank_status": "VERIFIED",
        "sync_source": "Synced Payee Master",
    },
    {
        "payee_id": "PAY-IP-204",
        "provider_name": "Carlos Rivera (IP)",
        "provider_type": "INDEPENDENT",
        "legal_name": "Carlos M. Rivera",
        "tax_id_type": "SSN",
        "tax_id_masked": "XXX-XX-9214",
        "w9_status": "PENDING",
        "payment_method": "ACH",
        "bank_name": "Civic Trust Bank",
        "routing_number_masked": "XXXXX0415",
        "account_number_masked": "XXXXXX2049",
        "account_type": "Checking",
        "payout_email": "carlos.rivera@example.com",
        "payment_terms": "Net 15",
        "linked_client_ids": "C-104",
        "bank_status": "PENDING_VERIFICATION",
        "sync_source": "Synced Payee Master",
    },
    {
        "payee_id": "PAY-IP-205",
        "provider_name": "Hannah Brooks (IP)",
        "provider_type": "INDEPENDENT",
        "legal_name": "Hannah E. Brooks",
        "tax_id_type": "SSN",
        "tax_id_masked": "XXX-XX-7760",
        "w9_status": "VERIFIED",
        "payment_method": "DIRECT_DEPOSIT",
        "bank_name": "Summit Federal Bank",
        "routing_number_masked": "XXXXX0520",
        "account_number_masked": "XXXXXX6193",
        "account_type": "Checking",
        "payout_email": "hannah.brooks@example.com",
        "payment_terms": "Net 15",
        "linked_client_ids": "C-101",
        "bank_status": "VERIFIED",
        "sync_source": "Synced Payee Master",
    },
    {
        "payee_id": "PAY-IP-206",
        "provider_name": "Neha Sharma (IP)",
        "provider_type": "INDEPENDENT",
        "legal_name": "Neha R. Sharma",
        "tax_id_type": "SSN",
        "tax_id_masked": "XXX-XX-2905",
        "w9_status": "VERIFIED",
        "payment_method": "ACH",
        "bank_name": "Harbor National Bank",
        "routing_number_masked": "XXXXX0389",
        "account_number_masked": "XXXXXX4417",
        "account_type": "Checking",
        "payout_email": "neha.sharma@example.com",
        "payment_terms": "Net 15",
        "linked_client_ids": "C-106",
        "bank_status": "VERIFIED",
        "sync_source": "Synced Payee Master",
    },
    {
        "payee_id": "PAY-AG-101",
        "provider_name": "CareFirst Home Health",
        "provider_type": "AGENCY",
        "legal_name": "CareFirst Home Health LLC",
        "tax_id_type": "EIN",
        "tax_id_masked": "XX-XXX4410",
        "w9_status": "VERIFIED",
        "payment_method": "ACH",
        "bank_name": "National Commercial Bank",
        "routing_number_masked": "XXXXX0601",
        "account_number_masked": "XXXXXX9012",
        "account_type": "Business Checking",
        "payout_email": "ap@carefirst-example.com",
        "payment_terms": "Net 30",
        "linked_client_ids": "C-103",
        "bank_status": "VERIFIED",
        "sync_source": "Synced Vendor Master",
    },
    {
        "payee_id": "PAY-AG-102",
        "provider_name": "Harmony Care Services",
        "provider_type": "AGENCY",
        "legal_name": "Harmony Care Services Inc.",
        "tax_id_type": "EIN",
        "tax_id_masked": "XX-XXX8832",
        "w9_status": "VERIFIED",
        "payment_method": "ACH",
        "bank_name": "Mercantile Bank Corp",
        "routing_number_masked": "XXXXX0714",
        "account_number_masked": "XXXXXX3358",
        "account_type": "Business Checking",
        "payout_email": "billing@harmony-example.com",
        "payment_terms": "Net 30",
        "linked_client_ids": "C-104",
        "bank_status": "VERIFIED",
        "sync_source": "Synced Vendor Master",
    },
    {
        "payee_id": "PAY-AG-103",
        "provider_name": "GoldenAge Home Support",
        "provider_type": "AGENCY",
        "legal_name": "GoldenAge Home Support LLC",
        "tax_id_type": "EIN",
        "tax_id_masked": "XX-XXX1297",
        "w9_status": "VERIFIED",
        "payment_method": "CHECK",
        "bank_name": "Valley Savings Bank",
        "routing_number_masked": "XXXXX0822",
        "account_number_masked": "XXXXXX1106",
        "account_type": "Business Checking",
        "payout_email": "remit@goldenage-example.com",
        "payment_terms": "Net 30",
        "linked_client_ids": "C-105",
        "bank_status": "ON_HOLD",
        "sync_source": "Synced Vendor Master",
    },
]

DEFAULT_CLIENT_PROFILES: List[Dict[str, Any]] = [
    {
        "client_id": "C-101",
        "client_name": "Margaret Ellis",
        "beneficiary_ssn_masked": "XXX-XX-1042",
        "member_id_masked": "MBR-****-4401",
        "funding_program": "State Home Care Waiver",
        "payer_bank_masked": "XXXXXX3019",
        "payer_account_label": "County Care Escrow #1",
        "contact_email": "m.ellis-family@example.com",
        "city_state": "Columbus, OH",
        "profile_status": "ACTIVE",
        "sync_source": "Synced Client Registry",
    },
    {
        "client_id": "C-102",
        "client_name": "Arthur Pendelton",
        "beneficiary_ssn_masked": "XXX-XX-2189",
        "member_id_masked": "MBR-****-4402",
        "funding_program": "State Home Care Waiver",
        "payer_bank_masked": "XXXXXX3019",
        "payer_account_label": "County Care Escrow #1",
        "contact_email": "a.pendelton-family@example.com",
        "city_state": "Cleveland, OH",
        "profile_status": "ACTIVE",
        "sync_source": "Synced Client Registry",
    },
    {
        "client_id": "C-103",
        "client_name": "Eleanor Vance",
        "beneficiary_ssn_masked": "XXX-XX-3374",
        "member_id_masked": "MBR-****-4403",
        "funding_program": "Medicaid HCBS",
        "payer_bank_masked": "XXXXXX4820",
        "payer_account_label": "HCBS Disbursement Pool",
        "contact_email": "e.vance-care@example.com",
        "city_state": "Cincinnati, OH",
        "profile_status": "ACTIVE",
        "sync_source": "Synced Client Registry",
    },
    {
        "client_id": "C-104",
        "client_name": "Robert Chen",
        "beneficiary_ssn_masked": "XXX-XX-4510",
        "member_id_masked": "MBR-****-4404",
        "funding_program": "Private Long-Term Care",
        "payer_bank_masked": "XXXXXX7711",
        "payer_account_label": "LTC Trust Account",
        "contact_email": "r.chen-billing@example.com",
        "city_state": "Dayton, OH",
        "profile_status": "ACTIVE",
        "sync_source": "Synced Client Registry",
    },
    {
        "client_id": "C-105",
        "client_name": "Dorothy Morales",
        "beneficiary_ssn_masked": "XXX-XX-5628",
        "member_id_masked": "MBR-****-4405",
        "funding_program": "Medicaid HCBS",
        "payer_bank_masked": "XXXXXX4820",
        "payer_account_label": "HCBS Disbursement Pool",
        "contact_email": "d.morales-care@example.com",
        "city_state": "Toledo, OH",
        "profile_status": "INACTIVE",
        "sync_source": "Synced Client Registry",
    },
    {
        "client_id": "C-106",
        "client_name": "Harold Whitaker",
        "beneficiary_ssn_masked": "XXX-XX-6791",
        "member_id_masked": "MBR-****-4406",
        "funding_program": "State Home Care Waiver",
        "payer_bank_masked": "XXXXXX3019",
        "payer_account_label": "County Care Escrow #1",
        "contact_email": "h.whitaker-family@example.com",
        "city_state": "Akron, OH",
        "profile_status": "ACTIVE",
        "sync_source": "Synced Client Registry",
    },
]


def mask_sensitive(raw_value: str, kind: str = "ACCOUNT") -> str:
    """Mask SSN, EIN, routing, or bank account numbers, keeping only the last 4 digits."""
    digits = "".join(ch for ch in (raw_value or "") if ch.isalnum())
    if not digits:
        return ""
    last4 = digits[-4:] if len(digits) >= 4 else digits
    k = kind.upper()
    if k == "SSN":
        return f"XXX-XX-{last4}"
    if k == "EIN":
        return f"XX-XXX{last4}"
    if k == "ROUTING":
        return f"XXXXX{last4}"
    if k == "MEMBER":
        return f"MBR-****-{last4}"
    return f"XXXXXX{last4}"


def utc_now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def get_connection(db_path: Path = DB_PATH) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(db_path: Path = DB_PATH, seed_refs: bool = True) -> None:
    """Create schema tables and optionally seed master rate cards & authorizations."""
    conn = get_connection(db_path)
    try:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS rate_cards (
                service_code TEXT PRIMARY KEY,
                service_name TEXT NOT NULL,
                approved_rate REAL NOT NULL,
                unit TEXT NOT NULL DEFAULT 'hour',
                effective_from TEXT NOT NULL,
                effective_to TEXT,
                notes TEXT DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS authorizations (
                auth_id TEXT PRIMARY KEY,
                client_id TEXT NOT NULL,
                client_name TEXT NOT NULL,
                max_weekly_hours REAL NOT NULL,
                valid_from TEXT NOT NULL,
                valid_to TEXT NOT NULL,
                approved_services TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'ACTIVE'
            );

            CREATE TABLE IF NOT EXISTS invoices (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                invoice_number TEXT NOT NULL,
                provider_name TEXT NOT NULL,
                provider_type TEXT NOT NULL DEFAULT 'AGENCY',
                client_id TEXT NOT NULL,
                client_name TEXT NOT NULL,
                invoice_date TEXT NOT NULL,
                period_start TEXT NOT NULL,
                period_end TEXT NOT NULL,
                billed_total REAL NOT NULL,
                calculated_total REAL NOT NULL,
                approved_total REAL NOT NULL,
                total_hours REAL NOT NULL,
                source_file TEXT,
                file_path TEXT,
                extraction_method TEXT DEFAULT 'pdfplumber',
                status TEXT NOT NULL,
                validation_summary TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                reviewed_by TEXT,
                review_note TEXT,
                payment_ref TEXT,
                paid_at TEXT
            );

            CREATE TABLE IF NOT EXISTS invoice_lines (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                invoice_id INTEGER NOT NULL,
                line_number INTEGER NOT NULL,
                service_date TEXT NOT NULL,
                start_time TEXT,
                end_time TEXT,
                caregiver_name TEXT,
                service_code TEXT NOT NULL,
                service_name TEXT NOT NULL,
                services_ticked TEXT DEFAULT '',
                hours REAL NOT NULL,
                billed_rate REAL NOT NULL,
                approved_rate REAL,
                billed_amount REAL NOT NULL,
                expected_amount REAL NOT NULL,
                line_status TEXT NOT NULL DEFAULT 'OK',
                line_issues TEXT DEFAULT '',
                FOREIGN KEY (invoice_id) REFERENCES invoices(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS validation_issues (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                invoice_id INTEGER NOT NULL,
                line_number INTEGER,
                rule_code TEXT NOT NULL,
                severity TEXT NOT NULL,
                message TEXT NOT NULL,
                expected_value TEXT,
                actual_value TEXT,
                FOREIGN KEY (invoice_id) REFERENCES invoices(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS payee_profiles (
                payee_id TEXT PRIMARY KEY,
                provider_name TEXT NOT NULL UNIQUE,
                provider_type TEXT NOT NULL DEFAULT 'INDEPENDENT',
                legal_name TEXT NOT NULL,
                tax_id_type TEXT NOT NULL DEFAULT 'SSN',
                tax_id_masked TEXT NOT NULL,
                w9_status TEXT NOT NULL DEFAULT 'VERIFIED',
                payment_method TEXT NOT NULL DEFAULT 'DIRECT_DEPOSIT',
                bank_name TEXT NOT NULL,
                routing_number_masked TEXT NOT NULL,
                account_number_masked TEXT NOT NULL,
                account_type TEXT NOT NULL DEFAULT 'Checking',
                payout_email TEXT DEFAULT '',
                payment_terms TEXT DEFAULT 'Net 15',
                linked_client_ids TEXT DEFAULT '',
                bank_status TEXT NOT NULL DEFAULT 'VERIFIED',
                sync_source TEXT DEFAULT 'Synced Payee Master',
                last_synced_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS client_profiles (
                client_id TEXT PRIMARY KEY,
                client_name TEXT NOT NULL,
                beneficiary_ssn_masked TEXT NOT NULL,
                member_id_masked TEXT NOT NULL,
                funding_program TEXT NOT NULL,
                payer_bank_masked TEXT NOT NULL,
                payer_account_label TEXT NOT NULL,
                contact_email TEXT DEFAULT '',
                city_state TEXT DEFAULT '',
                profile_status TEXT NOT NULL DEFAULT 'ACTIVE',
                sync_source TEXT DEFAULT 'Synced Client Registry',
                last_synced_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS audit_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                invoice_id INTEGER,
                invoice_number TEXT,
                action TEXT NOT NULL,
                actor TEXT NOT NULL,
                details TEXT,
                timestamp TEXT NOT NULL
            );
            """
        )
        if seed_refs:
            seed_reference_data(conn)
        # Safe additive migration for existing SQLite DBs
        existing_cols = {r["name"] for r in conn.execute("PRAGMA table_info(invoices)").fetchall()}
        if "payment_ref" not in existing_cols:
            conn.execute("ALTER TABLE invoices ADD COLUMN payment_ref TEXT")
        if "paid_at" not in existing_cols:
            conn.execute("ALTER TABLE invoices ADD COLUMN paid_at TEXT")
        conn.commit()
    finally:
        conn.close()


def seed_reference_data(conn: sqlite3.Connection) -> None:
    for rc in DEFAULT_RATE_CARDS:
        conn.execute(
            """
            INSERT OR IGNORE INTO rate_cards
            (service_code, service_name, approved_rate, unit, effective_from, effective_to, notes)
            VALUES (:service_code, :service_name, :approved_rate, :unit, :effective_from, :effective_to, :notes)
            """,
            rc,
        )
    for auth in DEFAULT_AUTHORIZATIONS:
        conn.execute(
            """
            INSERT OR IGNORE INTO authorizations
            (auth_id, client_id, client_name, max_weekly_hours, valid_from, valid_to, approved_services, status)
            VALUES (:auth_id, :client_id, :client_name, :max_weekly_hours, :valid_from, :valid_to, :approved_services, :status)
            """,
            auth,
        )
    now = utc_now_str()
    for payee in DEFAULT_PAYEE_PROFILES:
        row = dict(payee)
        row["last_synced_at"] = now
        conn.execute(
            """
            INSERT OR IGNORE INTO payee_profiles (
                payee_id, provider_name, provider_type, legal_name,
                tax_id_type, tax_id_masked, w9_status, payment_method,
                bank_name, routing_number_masked, account_number_masked, account_type,
                payout_email, payment_terms, linked_client_ids, bank_status,
                sync_source, last_synced_at
            ) VALUES (
                :payee_id, :provider_name, :provider_type, :legal_name,
                :tax_id_type, :tax_id_masked, :w9_status, :payment_method,
                :bank_name, :routing_number_masked, :account_number_masked, :account_type,
                :payout_email, :payment_terms, :linked_client_ids, :bank_status,
                :sync_source, :last_synced_at
            )
            """,
            row,
        )
    for client in DEFAULT_CLIENT_PROFILES:
        row = dict(client)
        row["last_synced_at"] = now
        conn.execute(
            """
            INSERT OR IGNORE INTO client_profiles (
                client_id, client_name, beneficiary_ssn_masked, member_id_masked,
                funding_program, payer_bank_masked, payer_account_label,
                contact_email, city_state, profile_status, sync_source, last_synced_at
            ) VALUES (
                :client_id, :client_name, :beneficiary_ssn_masked, :member_id_masked,
                :funding_program, :payer_bank_masked, :payer_account_label,
                :contact_email, :city_state, :profile_status, :sync_source, :last_synced_at
            )
            """,
            row,
        )


def log_audit(
    conn: sqlite3.Connection,
    action: str,
    actor: str,
    details: str,
    invoice_id: Optional[int] = None,
    invoice_number: Optional[str] = None,
) -> None:
    conn.execute(
        """
        INSERT INTO audit_log (invoice_id, invoice_number, action, actor, details, timestamp)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (invoice_id, invoice_number, action, actor, details, utc_now_str()),
    )


def get_rate_cards(db_path: Path = DB_PATH) -> List[Dict[str, Any]]:
    conn = get_connection(db_path)
    try:
        rows = conn.execute("SELECT * FROM rate_cards ORDER BY service_code").fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def upsert_rate_card(record: Dict[str, Any], db_path: Path = DB_PATH) -> None:
    conn = get_connection(db_path)
    try:
        conn.execute(
            """
            INSERT INTO rate_cards
            (service_code, service_name, approved_rate, unit, effective_from, effective_to, notes)
            VALUES (:service_code, :service_name, :approved_rate, :unit, :effective_from, :effective_to, :notes)
            ON CONFLICT(service_code) DO UPDATE SET
                service_name = excluded.service_name,
                approved_rate = excluded.approved_rate,
                unit = excluded.unit,
                effective_from = excluded.effective_from,
                effective_to = excluded.effective_to,
                notes = excluded.notes
            """,
            record,
        )
        log_audit(conn, "RATE_CARD_UPDATED", "Admin", f"Upserted {record['service_code']} @ ${record['approved_rate']:.2f}/hr")
        conn.commit()
    finally:
        conn.close()


def get_authorizations(db_path: Path = DB_PATH) -> List[Dict[str, Any]]:
    conn = get_connection(db_path)
    try:
        rows = conn.execute("SELECT * FROM authorizations ORDER BY client_id").fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def upsert_authorization(record: Dict[str, Any], db_path: Path = DB_PATH) -> None:
    conn = get_connection(db_path)
    try:
        conn.execute(
            """
            INSERT INTO authorizations
            (auth_id, client_id, client_name, max_weekly_hours, valid_from, valid_to, approved_services, status)
            VALUES (:auth_id, :client_id, :client_name, :max_weekly_hours, :valid_from, :valid_to, :approved_services, :status)
            ON CONFLICT(auth_id) DO UPDATE SET
                client_id = excluded.client_id,
                client_name = excluded.client_name,
                max_weekly_hours = excluded.max_weekly_hours,
                valid_from = excluded.valid_from,
                valid_to = excluded.valid_to,
                approved_services = excluded.approved_services,
                status = excluded.status
            """,
            record,
        )
        log_audit(
            conn,
            "AUTHORIZATION_UPDATED",
            "Admin",
            f"Upserted {record['auth_id']} for {record['client_id']} ({record['max_weekly_hours']} hrs/wk)",
        )
        conn.commit()
    finally:
        conn.close()


def save_validated_invoice(
    invoice_data: Dict[str, Any],
    validation_result: Dict[str, Any],
    db_path: Path = DB_PATH,
    actor: str = "Auto-Validator",
) -> int:
    """Persist an extracted invoice, its line items, validation issues, and audit entry."""
    conn = get_connection(db_path)
    now = utc_now_str()
    try:
        cursor = conn.execute(
            """
            INSERT INTO invoices (
                invoice_number, provider_name, provider_type, client_id, client_name,
                invoice_date, period_start, period_end,
                billed_total, calculated_total, approved_total, total_hours,
                source_file, file_path, extraction_method,
                status, validation_summary, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                invoice_data["invoice_number"],
                invoice_data["provider_name"],
                invoice_data.get("provider_type", "AGENCY"),
                invoice_data["client_id"],
                invoice_data["client_name"],
                invoice_data["invoice_date"],
                invoice_data["period_start"],
                invoice_data["period_end"],
                float(invoice_data["billed_total"]),
                float(validation_result["calculated_total"]),
                float(validation_result["approved_total"]),
                float(validation_result["total_hours"]),
                invoice_data.get("source_file", ""),
                invoice_data.get("file_path", ""),
                invoice_data.get("extraction_method", "pdfplumber"),
                validation_result["status"],
                validation_result["summary"],
                now,
                now,
            ),
        )
        invoice_id = int(cursor.lastrowid)

        for line in validation_result["lines"]:
            conn.execute(
                """
                INSERT INTO invoice_lines (
                    invoice_id, line_number, service_date, start_time, end_time,
                    caregiver_name, service_code, service_name, services_ticked, hours,
                    billed_rate, approved_rate, billed_amount, expected_amount,
                    line_status, line_issues
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    invoice_id,
                    int(line["line_number"]),
                    line["service_date"],
                    line.get("start_time", ""),
                    line.get("end_time", ""),
                    line.get("caregiver_name", ""),
                    line["service_code"],
                    line["service_name"],
                    line.get("services_ticked", ""),
                    float(line["hours"]),
                    float(line["billed_rate"]),
                    float(line["approved_rate"]) if line.get("approved_rate") is not None else None,
                    float(line["billed_amount"]),
                    float(line["expected_amount"]),
                    line["line_status"],
                    line["line_issues"],
                ),
            )

        for issue in validation_result["issues"]:
            conn.execute(
                """
                INSERT INTO validation_issues (
                    invoice_id, line_number, rule_code, severity,
                    message, expected_value, actual_value
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    invoice_id,
                    issue.get("line_number"),
                    issue["rule_code"],
                    issue["severity"],
                    issue["message"],
                    str(issue.get("expected_value", "")),
                    str(issue.get("actual_value", "")),
                ),
            )

        log_audit(
            conn,
            f"INGESTED_{validation_result['status']}",
            actor,
            validation_result["summary"],
            invoice_id=invoice_id,
            invoice_number=invoice_data["invoice_number"],
        )
        conn.commit()
        return invoice_id
    finally:
        conn.close()


def get_invoices(status_filter: Optional[List[str]] = None, db_path: Path = DB_PATH) -> List[Dict[str, Any]]:
    conn = get_connection(db_path)
    try:
        if status_filter:
            placeholders = ",".join("?" for _ in status_filter)
            rows = conn.execute(
                f"SELECT * FROM invoices WHERE status IN ({placeholders}) ORDER BY id DESC",
                tuple(status_filter),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM invoices ORDER BY id DESC").fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_invoice_detail(invoice_id: int, db_path: Path = DB_PATH) -> Optional[Dict[str, Any]]:
    conn = get_connection(db_path)
    try:
        row = conn.execute("SELECT * FROM invoices WHERE id = ?", (invoice_id,)).fetchone()
        if not row:
            return None
        lines = conn.execute(
            "SELECT * FROM invoice_lines WHERE invoice_id = ? ORDER BY line_number",
            (invoice_id,),
        ).fetchall()
        issues = conn.execute(
            "SELECT * FROM validation_issues WHERE invoice_id = ? ORDER BY severity, id",
            (invoice_id,),
        ).fetchall()
        result = dict(row)
        result["lines"] = [dict(l) for l in lines]
        result["issues"] = [dict(i) for i in issues]
        return result
    finally:
        conn.close()


def update_invoice_status(
    invoice_id: int,
    new_status: str,
    reviewer: str,
    note: str = "",
    db_path: Path = DB_PATH,
) -> None:
    conn = get_connection(db_path)
    try:
        row = conn.execute("SELECT invoice_number, status FROM invoices WHERE id = ?", (invoice_id,)).fetchone()
        if not row:
            return
        old_status = row["status"]
        inv_num = row["invoice_number"]
        conn.execute(
            """
            UPDATE invoices
            SET status = ?, reviewed_by = ?, review_note = ?, updated_at = ?
            WHERE id = ?
            """,
            (new_status, reviewer, note, utc_now_str(), invoice_id),
        )
        log_audit(
            conn,
            f"STATUS_CHANGED_{new_status}",
            reviewer,
            f"{old_status} -> {new_status}" + (f" | Note: {note}" if note else ""),
            invoice_id=invoice_id,
            invoice_number=inv_num,
        )
        conn.commit()
    finally:
        conn.close()


def save_human_verified_invoice(
    invoice_id: int,
    edited_lines: List[Dict[str, Any]],
    reviewer: str,
    note: str = "",
    new_status: str = "MANUALLY_APPROVED",
    db_path: Path = DB_PATH,
) -> Dict[str, float]:
    """Persist human-reviewed/edited line items, recompute invoice totals, and log audit entry."""
    conn = get_connection(db_path)
    now = utc_now_str()
    try:
        row = conn.execute("SELECT invoice_number, status FROM invoices WHERE id = ?", (invoice_id,)).fetchone()
        if not row:
            raise ValueError(f"Invoice {invoice_id} not found.")
        inv_num = row["invoice_number"]
        old_status = row["status"]

        total_hours = 0.0
        calculated_total = 0.0
        approved_total = 0.0

        rate_rows = conn.execute("SELECT service_code, approved_rate, service_name FROM rate_cards").fetchall()
        rate_map = {r["service_code"].strip().upper(): dict(r) for r in rate_rows}

        for line in edited_lines:
            hrs = round(float(line.get("hours", 0.0)), 2)
            billed_rate = round(float(line.get("billed_rate", 0.0)), 2)
            line_amt = round(float(line.get("billed_amount", hrs * billed_rate)), 2)
            svc_code = str(line.get("service_code", "")).strip().upper()
            rc = rate_map.get(svc_code)
            approved_rate = round(float(rc["approved_rate"]), 2) if rc else None
            expected_amt = round(hrs * approved_rate, 2) if approved_rate is not None else round(hrs * billed_rate, 2)
            svc_name = str(line.get("service_name", "")).strip() or (rc["service_name"] if rc else svc_code)

            total_hours += hrs
            calculated_total += line_amt
            approved_total += expected_amt

            conn.execute(
                """
                UPDATE invoice_lines
                SET service_date = ?, start_time = ?, end_time = ?,
                    caregiver_name = ?, service_code = ?, service_name = ?,
                    services_ticked = ?, hours = ?, billed_rate = ?,
                    approved_rate = ?, billed_amount = ?, expected_amount = ?,
                    line_status = 'OK', line_issues = 'Verified by human'
                WHERE invoice_id = ? AND line_number = ?
                """,
                (
                    str(line.get("service_date", "")).strip(),
                    str(line.get("start_time", "")).strip(),
                    str(line.get("end_time", "")).strip(),
                    str(line.get("caregiver_name", "")).strip(),
                    svc_code,
                    svc_name,
                    str(line.get("services_ticked", "")).strip(),
                    hrs,
                    billed_rate,
                    approved_rate,
                    line_amt,
                    expected_amt,
                    invoice_id,
                    int(line["line_number"]),
                ),
            )

        total_hours = round(total_hours, 2)
        calculated_total = round(calculated_total, 2)
        approved_total = round(approved_total, 2)

        summary = f"Human re-verified & saved ({total_hours:.2f} hrs, ${approved_total:.2f})."
        conn.execute(
            """
            UPDATE invoices
            SET calculated_total = ?, approved_total = ?, total_hours = ?,
                status = ?, validation_summary = ?, reviewed_by = ?,
                review_note = ?, updated_at = ?
            WHERE id = ?
            """,
            (calculated_total, approved_total, total_hours, new_status, summary, reviewer, note, now, invoice_id),
        )
        log_audit(
            conn,
            f"HUMAN_REVERIFIED_{new_status}",
            reviewer,
            f"{old_status} -> {new_status} | {summary}" + (f" | Note: {note}" if note else ""),
            invoice_id=invoice_id,
            invoice_number=inv_num,
        )
        conn.commit()
        return {
            "total_hours": total_hours,
            "calculated_total": calculated_total,
            "approved_total": approved_total,
        }
    finally:
        conn.close()


def pay_single_invoice(
    invoice_id: int,
    actor: str = "AP Manager",
    payment_ref: str = "",
    db_path: Path = DB_PATH,
) -> Dict[str, Any]:
    """Mark a single approved bill as PAID with a payment confirmation reference and audit log."""
    conn = get_connection(db_path)
    now = utc_now_str()
    try:
        row = conn.execute(
            "SELECT invoice_number, provider_name, approved_total, status FROM invoices WHERE id = ?",
            (invoice_id,),
        ).fetchone()
        if not row:
            raise ValueError(f"Invoice #{invoice_id} not found.")
        if row["status"] not in ("AUTO_APPROVED", "MANUALLY_APPROVED"):
            raise ValueError(
                f"Invoice {row['invoice_number']} has status '{row['status']}' and must be approved before payment."
            )
        payee = conn.execute(
            "SELECT payee_id, bank_name, account_number_masked, payment_method FROM payee_profiles WHERE LOWER(TRIM(provider_name)) = LOWER(TRIM(?))",
            (row["provider_name"],),
        ).fetchone()
        ref = payment_ref.strip() or f"TXN-{datetime.now().strftime('%Y%m%d%H%M%S')}-{invoice_id}"
        conn.execute(
            """
            UPDATE invoices
            SET status = 'PAID', reviewed_by = ?, payment_ref = ?, paid_at = ?, updated_at = ?
            WHERE id = ?
            """,
            (actor, ref, now, now, invoice_id),
        )
        bank_note = (
            f"{payee['bank_name']} {payee['account_number_masked']} ({payee['payment_method']})"
            if payee
            else "No synced bank profile"
        )
        log_audit(
            conn,
            "SINGLE_PAYMENT_DISBURSED",
            actor,
            f"Ref: {ref} | Amount: ${float(row['approved_total']):.2f} -> {bank_note} (prev: {row['status']})",
            invoice_id=invoice_id,
            invoice_number=row["invoice_number"],
        )
        conn.commit()
        return {
            "invoice_id": invoice_id,
            "invoice_number": row["invoice_number"],
            "amount": float(row["approved_total"]),
            "payment_ref": ref,
            "paid_at": now,
            "bank_summary": bank_note,
        }
    finally:
        conn.close()


def mark_invoices_paid(invoice_ids: List[int], actor: str = "AP Manager", db_path: Path = DB_PATH) -> int:
    if not invoice_ids:
        return 0
    conn = get_connection(db_path)
    now = utc_now_str()
    batch_stamp = datetime.now().strftime("%Y%m%d%H%M%S")
    try:
        count = 0
        for inv_id in invoice_ids:
            row = conn.execute("SELECT invoice_number, status FROM invoices WHERE id = ?", (inv_id,)).fetchone()
            if row and row["status"] in ("AUTO_APPROVED", "MANUALLY_APPROVED"):
                ref = f"BATCH-{batch_stamp}-{inv_id}"
                conn.execute(
                    "UPDATE invoices SET status = 'PAID', reviewed_by = ?, payment_ref = ?, paid_at = ?, updated_at = ? WHERE id = ?",
                    (actor, ref, now, now, inv_id),
                )
                log_audit(
                    conn,
                    "PAYMENT_BATCH_EXPORTED",
                    actor,
                    f"Ref: {ref} | Marked PAID in batch export (prev: {row['status']})",
                    invoice_id=inv_id,
                    invoice_number=row["invoice_number"],
                )
                count += 1
        conn.commit()
        return count
    finally:
        conn.close()


def get_payee_profiles(db_path: Path = DB_PATH) -> List[Dict[str, Any]]:
    conn = get_connection(db_path)
    try:
        rows = conn.execute("SELECT * FROM payee_profiles ORDER BY provider_type DESC, payee_id").fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_payee_by_provider(provider_name: str, db_path: Path = DB_PATH) -> Optional[Dict[str, Any]]:
    conn = get_connection(db_path)
    try:
        row = conn.execute(
            "SELECT * FROM payee_profiles WHERE LOWER(TRIM(provider_name)) = LOWER(TRIM(?))",
            (provider_name or "",),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def upsert_payee_profile(record: Dict[str, Any], actor: str = "Admin", db_path: Path = DB_PATH) -> None:
    """Save a payee banking & tax profile with mandatory last-4 masking for sensitive IDs."""
    rec = dict(record)
    tax_type = str(rec.get("tax_id_type", "SSN")).upper()
    rec["tax_id_type"] = tax_type
    rec["tax_id_masked"] = mask_sensitive(str(rec.get("tax_id_masked", "")), tax_type)
    rec["routing_number_masked"] = mask_sensitive(str(rec.get("routing_number_masked", "")), "ROUTING")
    rec["account_number_masked"] = mask_sensitive(str(rec.get("account_number_masked", "")), "ACCOUNT")
    rec["last_synced_at"] = utc_now_str()

    conn = get_connection(db_path)
    try:
        conn.execute(
            """
            INSERT INTO payee_profiles (
                payee_id, provider_name, provider_type, legal_name,
                tax_id_type, tax_id_masked, w9_status, payment_method,
                bank_name, routing_number_masked, account_number_masked, account_type,
                payout_email, payment_terms, linked_client_ids, bank_status,
                sync_source, last_synced_at
            ) VALUES (
                :payee_id, :provider_name, :provider_type, :legal_name,
                :tax_id_type, :tax_id_masked, :w9_status, :payment_method,
                :bank_name, :routing_number_masked, :account_number_masked, :account_type,
                :payout_email, :payment_terms, :linked_client_ids, :bank_status,
                :sync_source, :last_synced_at
            )
            ON CONFLICT(payee_id) DO UPDATE SET
                provider_name = excluded.provider_name,
                provider_type = excluded.provider_type,
                legal_name = excluded.legal_name,
                tax_id_type = excluded.tax_id_type,
                tax_id_masked = excluded.tax_id_masked,
                w9_status = excluded.w9_status,
                payment_method = excluded.payment_method,
                bank_name = excluded.bank_name,
                routing_number_masked = excluded.routing_number_masked,
                account_number_masked = excluded.account_number_masked,
                account_type = excluded.account_type,
                payout_email = excluded.payout_email,
                payment_terms = excluded.payment_terms,
                linked_client_ids = excluded.linked_client_ids,
                bank_status = excluded.bank_status,
                sync_source = excluded.sync_source,
                last_synced_at = excluded.last_synced_at
            """,
            rec,
        )
        log_audit(
            conn,
            "PAYEE_PROFILE_SYNCED",
            actor,
            f"{rec['payee_id']} ({rec['provider_name']}) | {rec['tax_id_type']}: {rec['tax_id_masked']} | Bank: {rec['bank_status']}",
        )
        conn.commit()
    finally:
        conn.close()


def get_client_profiles(db_path: Path = DB_PATH) -> List[Dict[str, Any]]:
    conn = get_connection(db_path)
    try:
        rows = conn.execute("SELECT * FROM client_profiles ORDER BY client_id").fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_client_profile(client_id: str, db_path: Path = DB_PATH) -> Optional[Dict[str, Any]]:
    conn = get_connection(db_path)
    try:
        row = conn.execute(
            "SELECT * FROM client_profiles WHERE UPPER(TRIM(client_id)) = UPPER(TRIM(?))",
            (client_id or "",),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def upsert_client_profile(record: Dict[str, Any], actor: str = "Admin", db_path: Path = DB_PATH) -> None:
    """Save a synced client/beneficiary profile with masked SSN, Member ID, and payer account."""
    rec = dict(record)
    rec["beneficiary_ssn_masked"] = mask_sensitive(str(rec.get("beneficiary_ssn_masked", "")), "SSN")
    rec["member_id_masked"] = mask_sensitive(str(rec.get("member_id_masked", "")), "MEMBER")
    rec["payer_bank_masked"] = mask_sensitive(str(rec.get("payer_bank_masked", "")), "ACCOUNT")
    rec["last_synced_at"] = utc_now_str()

    conn = get_connection(db_path)
    try:
        conn.execute(
            """
            INSERT INTO client_profiles (
                client_id, client_name, beneficiary_ssn_masked, member_id_masked,
                funding_program, payer_bank_masked, payer_account_label,
                contact_email, city_state, profile_status, sync_source, last_synced_at
            ) VALUES (
                :client_id, :client_name, :beneficiary_ssn_masked, :member_id_masked,
                :funding_program, :payer_bank_masked, :payer_account_label,
                :contact_email, :city_state, :profile_status, :sync_source, :last_synced_at
            )
            ON CONFLICT(client_id) DO UPDATE SET
                client_name = excluded.client_name,
                beneficiary_ssn_masked = excluded.beneficiary_ssn_masked,
                member_id_masked = excluded.member_id_masked,
                funding_program = excluded.funding_program,
                payer_bank_masked = excluded.payer_bank_masked,
                payer_account_label = excluded.payer_account_label,
                contact_email = excluded.contact_email,
                city_state = excluded.city_state,
                profile_status = excluded.profile_status,
                sync_source = excluded.sync_source,
                last_synced_at = excluded.last_synced_at
            """,
            rec,
        )
        log_audit(
            conn,
            "CLIENT_PROFILE_SYNCED",
            actor,
            f"{rec['client_id']} ({rec['client_name']}) | SSN: {rec['beneficiary_ssn_masked']} | Status: {rec['profile_status']}",
        )
        conn.commit()
    finally:
        conn.close()


def get_audit_log(limit: int = 100, db_path: Path = DB_PATH) -> List[Dict[str, Any]]:
    conn = get_connection(db_path)
    try:
        rows = conn.execute(
            "SELECT * FROM audit_log ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def clear_invoices(db_path: Path = DB_PATH) -> None:
    """Clear only invoices/lines/issues while keeping rate cards and authorizations."""
    conn = get_connection(db_path)
    try:
        conn.executescript(
            """
            DELETE FROM validation_issues;
            DELETE FROM invoice_lines;
            DELETE FROM invoices;
            """
        )
        log_audit(conn, "DEMO_RESET", "System", "Cleared all invoices for re-seeding.")
        conn.commit()
    finally:
        conn.close()


def count_invoices(db_path: Path = DB_PATH) -> int:
    conn = get_connection(db_path)
    try:
        row = conn.execute("SELECT COUNT(*) AS cnt FROM invoices").fetchone()
        return int(row["cnt"])
    finally:
        conn.close()
