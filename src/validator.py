"""Rule-based AP validation engine for Home Care invoices."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .db import DB_PATH, get_connection

REJECT_RULES = {
    "DUPLICATE_INVOICE",
    "AUTH_CAP_EXCEEDED",
    "AUTH_EXPIRED",
    "MISSING_AUTHORIZATION",
}


def _parse_date(date_str: str) -> Optional[datetime]:
    if not date_str:
        return None
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%d-%m-%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(date_str.strip(), fmt)
        except ValueError:
            continue
    return None


def _parse_time_minutes(time_str: str) -> Optional[int]:
    if not time_str:
        return None
    s = time_str.strip().upper()
    for fmt in ("%H:%M", "%I:%M %p", "%I:%M%p"):
        try:
            dt = datetime.strptime(s, fmt)
            return dt.hour * 60 + dt.minute
        except ValueError:
            continue
    return None


def _week_key(date_str: str) -> str:
    dt = _parse_date(date_str)
    if not dt:
        return "UNKNOWN"
    monday = dt - timedelta(days=dt.weekday())
    return monday.strftime("%Y-%m-%d")


def _times_overlap(s1: int, e1: int, s2: int, e2: int) -> bool:
    return s1 < e2 and s2 < e1


def validate_invoice(invoice_data: Dict[str, Any], db_path: Path = DB_PATH) -> Dict[str, Any]:
    """Validate an extracted invoice dict against master rate cards, authorizations, and prior invoices."""
    conn = get_connection(db_path)
    try:
        rate_rows = conn.execute("SELECT * FROM rate_cards").fetchall()
        rate_map = {r["service_code"].strip().upper(): dict(r) for r in rate_rows}

        auth_rows = conn.execute("SELECT * FROM authorizations").fetchall()
        auth_by_client: Dict[str, Dict[str, Any]] = {}
        for r in auth_rows:
            d = dict(r)
            auth_by_client[d["client_id"].strip().upper()] = d

        existing_invoices = [
            dict(r)
            for r in conn.execute(
                "SELECT id, invoice_number, provider_name, client_id, status FROM invoices"
            ).fetchall()
        ]
        payee_rows = conn.execute("SELECT * FROM payee_profiles").fetchall()
        payee_by_name = {r["provider_name"].strip().lower(): dict(r) for r in payee_rows}
        existing_lines = [
            dict(r)
            for r in conn.execute(
                """
                SELECT il.*, i.invoice_number, i.provider_name, i.client_id, i.status AS inv_status
                FROM invoice_lines il
                JOIN invoices i ON i.id = il.invoice_id
                """
            ).fetchall()
        ]
    finally:
        conn.close()

    issues: List[Dict[str, Any]] = []
    validated_lines: List[Dict[str, Any]] = []

    inv_num = str(invoice_data.get("invoice_number", "")).strip()
    provider = str(invoice_data.get("provider_name", "")).strip()
    provider_type = str(invoice_data.get("provider_type", "AGENCY")).strip().upper()
    client_id = str(invoice_data.get("client_id", "")).strip().upper()
    billed_total = round(float(invoice_data.get("billed_total", 0.0)), 2)

    # 1. Exact duplicate invoice number check
    for ex in existing_invoices:
        if ex["invoice_number"].strip().upper() == inv_num.upper() and inv_num:
            issues.append(
                {
                    "line_number": None,
                    "rule_code": "DUPLICATE_INVOICE",
                    "severity": "CRITICAL",
                    "message": f"Invoice number {inv_num} already exists in the system (status: {ex['status']}).",
                    "expected_value": "Unique invoice number",
                    "actual_value": inv_num,
                }
            )
            break

    # 1b. Synced Payee Banking & Tax (SSN/EIN & W-9) Readiness Check
    payee = payee_by_name.get(provider.lower())
    if not payee:
        issues.append(
            {
                "line_number": None,
                "rule_code": "PAYEE_PROFILE_MISSING",
                "severity": "WARNING",
                "message": f"No synced banking/tax profile found for payee '{provider}'. Add masked bank & SSN/EIN details before payout.",
                "expected_value": "Synced verified payee profile",
                "actual_value": "Not found",
            }
        )
    else:
        if str(payee.get("bank_status", "")).upper() != "VERIFIED":
            issues.append(
                {
                    "line_number": None,
                    "rule_code": "BANK_NOT_VERIFIED",
                    "severity": "WARNING",
                    "message": (
                        f"Payee {payee['payee_id']} bank account ({payee['bank_name']} {payee['account_number_masked']}) "
                        f"status is {payee['bank_status']}. Verify before releasing payment."
                    ),
                    "expected_value": "VERIFIED",
                    "actual_value": payee["bank_status"],
                }
            )
        if str(payee.get("w9_status", "")).upper() != "VERIFIED":
            issues.append(
                {
                    "line_number": None,
                    "rule_code": "TAX_W9_PENDING",
                    "severity": "WARNING",
                    "message": (
                        f"Payee {payee['payee_id']} W-9 / {payee['tax_id_type']} ({payee['tax_id_masked']}) "
                        f"status is {payee['w9_status']}."
                    ),
                    "expected_value": "VERIFIED",
                    "actual_value": payee["w9_status"],
                }
            )

    # 2. Client authorization lookup
    auth = auth_by_client.get(client_id)
    approved_services: List[str] = []
    if not auth:
        issues.append(
            {
                "line_number": None,
                "rule_code": "MISSING_AUTHORIZATION",
                "severity": "CRITICAL",
                "message": f"No active care authorization found for client {client_id}.",
                "expected_value": "Active authorization record",
                "actual_value": client_id or "MISSING",
            }
        )
    else:
        raw_svcs = str(auth.get("approved_services", "")).strip()
        approved_services = [s.strip().upper() for s in raw_svcs.split(",") if s.strip()]

    # Track hours per week for this client (existing non-rejected + this invoice)
    existing_weekly_hours: Dict[str, float] = defaultdict(float)
    for exl in existing_lines:
        if exl["client_id"].strip().upper() == client_id and exl["inv_status"] != "REJECTED":
            wk = _week_key(exl["service_date"])
            existing_weekly_hours[wk] += float(exl["hours"])

    current_weekly_hours: Dict[str, float] = defaultdict(float)
    seen_shifts_in_invoice: List[Tuple[int, str, str, int, int]] = []

    calculated_total = 0.0
    approved_total = 0.0
    total_hours = 0.0

    raw_lines = invoice_data.get("lines", [])
    for idx, raw_line in enumerate(raw_lines, start=1):
        line_num = int(raw_line.get("line_number", idx))
        svc_date = str(raw_line.get("service_date", "")).strip()
        start_time = str(raw_line.get("start_time", "") or "").strip()
        end_time = str(raw_line.get("end_time", "") or "").strip()
        caregiver = str(raw_line.get("caregiver_name", "") or "").strip()
        svc_code = str(raw_line.get("service_code", "")).strip().upper()
        svc_name = str(raw_line.get("service_name", "") or "").strip()
        services_ticked = str(raw_line.get("services_ticked", "") or "").strip()
        hours = round(float(raw_line.get("hours", 0.0)), 2)
        billed_rate = round(float(raw_line.get("billed_rate", 0.0)), 2)
        billed_amount = round(float(raw_line.get("billed_amount", 0.0)), 2)

        line_issues: List[str] = []
        line_severity = "OK"

        def add_line_issue(rule_code: str, severity: str, msg: str, expected: Any, actual: Any) -> None:
            nonlocal line_severity
            issues.append(
                {
                    "line_number": line_num,
                    "rule_code": rule_code,
                    "severity": severity,
                    "message": msg,
                    "expected_value": str(expected),
                    "actual_value": str(actual),
                }
            )
            line_issues.append(rule_code)
            if severity == "CRITICAL":
                line_severity = "FAIL"
            elif severity == "WARNING" and line_severity != "FAIL":
                line_severity = "WARN"

        # 3. Line math check
        calc_line = round(hours * billed_rate, 2)
        calculated_total += billed_amount
        total_hours += hours

        if abs(calc_line - billed_amount) > 0.02:
            add_line_issue(
                "LINE_MATH_ERROR",
                "CRITICAL",
                f"Line {line_num}: {hours:.2f} hrs × ${billed_rate:.2f} should be ${calc_line:.2f}, billed ${billed_amount:.2f}.",
                f"${calc_line:.2f}",
                f"${billed_amount:.2f}",
            )

        # 4. Rate card check
        rc = rate_map.get(svc_code)
        approved_rate: Optional[float] = None
        if not rc:
            add_line_issue(
                "MISSING_RATE_CODE",
                "CRITICAL",
                f"Line {line_num}: Service code '{svc_code}' is not in the approved rate card.",
                "Valid rate card code",
                svc_code,
            )
            expected_amount = calc_line
        else:
            approved_rate = round(float(rc["approved_rate"]), 2)
            if not svc_name:
                svc_name = rc["service_name"]
            expected_amount = round(hours * approved_rate, 2)
            if abs(billed_rate - approved_rate) > 0.01:
                diff = billed_rate - approved_rate
                sev = "CRITICAL" if diff > 0 else "WARNING"
                direction = "above" if diff > 0 else "below"
                add_line_issue(
                    "RATE_MISMATCH",
                    sev,
                    f"Line {line_num}: {svc_code} billed at ${billed_rate:.2f}/hr (${abs(diff):.2f}/hr {direction} approved ${approved_rate:.2f}/hr).",
                    f"${approved_rate:.2f}/hr",
                    f"${billed_rate:.2f}/hr",
                )

        approved_total += expected_amount

        # 5. Authorization date & allowed service check
        if auth:
            svc_dt = _parse_date(svc_date)
            valid_from = _parse_date(auth["valid_from"])
            valid_to = _parse_date(auth["valid_to"])
            if auth["status"].upper() != "ACTIVE" or (
                svc_dt and valid_from and valid_to and not (valid_from <= svc_dt <= valid_to)
            ):
                add_line_issue(
                    "AUTH_EXPIRED",
                    "CRITICAL",
                    f"Line {line_num}: Service date {svc_date} is outside authorization {auth['auth_id']} ({auth['valid_from']} to {auth['valid_to']}, status: {auth['status']}).",
                    f"{auth['valid_from']} to {auth['valid_to']} (ACTIVE)",
                    f"{svc_date} ({auth['status']})",
                )
            if "*" not in approved_services and svc_code not in approved_services:
                add_line_issue(
                    "UNAUTHORIZED_SERVICE",
                    "CRITICAL",
                    f"Line {line_num}: Service {svc_code} is not approved under {auth['auth_id']} (allowed: {', '.join(approved_services)}).",
                    ", ".join(approved_services),
                    svc_code,
                )

        # Accumulate weekly hours
        current_weekly_hours[_week_key(svc_date)] += hours

        # 6. Shift duration consistency check
        s_min = _parse_time_minutes(start_time)
        e_min = _parse_time_minutes(end_time)
        if s_min is not None and e_min is not None and e_min > s_min:
            shift_hours = round((e_min - s_min) / 60.0, 2)
            if abs(shift_hours - hours) > 0.05:
                add_line_issue(
                    "SHIFT_DURATION_MISMATCH",
                    "WARNING",
                    f"Line {line_num}: Shift {start_time}-{end_time} spans {shift_hours:.2f} hrs, but {hours:.2f} hrs billed.",
                    f"{shift_hours:.2f} hrs",
                    f"{hours:.2f} hrs",
                )

        # 7. Overlapping shift check (same caregiver + same date)
        if caregiver and svc_date and s_min is not None and e_min is not None and e_min > s_min:
            cg_key = caregiver.lower()
            for prev_line, prev_cg, prev_date, ps, pe in seen_shifts_in_invoice:
                if prev_cg == cg_key and prev_date == svc_date and _times_overlap(s_min, e_min, ps, pe):
                    add_line_issue(
                        "OVERLAPPING_SHIFT",
                        "CRITICAL",
                        f"Line {line_num}: Caregiver {caregiver} has overlapping shifts on {svc_date} (conflicts with line {prev_line}).",
                        "Non-overlapping time windows",
                        f"{start_time}-{end_time}",
                    )
                    break
            else:
                for exl in existing_lines:
                    if exl["inv_status"] == "REJECTED":
                        continue
                    if (
                        str(exl.get("caregiver_name", "")).strip().lower() == cg_key
                        and str(exl.get("service_date", "")).strip() == svc_date
                    ):
                        es = _parse_time_minutes(str(exl.get("start_time", "")))
                        ee = _parse_time_minutes(str(exl.get("end_time", "")))
                        if es is not None and ee is not None and _times_overlap(s_min, e_min, es, ee):
                            add_line_issue(
                                "OVERLAPPING_SHIFT",
                                "CRITICAL",
                                f"Line {line_num}: Caregiver {caregiver} overlaps with {exl['invoice_number']} ({exl['start_time']}-{exl['end_time']}) on {svc_date}.",
                                "Non-overlapping time windows",
                                f"{start_time}-{end_time}",
                            )
                            break
            seen_shifts_in_invoice.append((line_num, cg_key, svc_date, s_min, e_min))

        # 8. Independent Provider ADL tick-mark verification (5 basic home care services)
        if provider_type == "INDEPENDENT" and svc_code in ("PC-100", "PC-OT") and not services_ticked:
            add_line_issue(
                "MISSING_ADL_CHECKMARKS",
                "WARNING",
                f"Line {line_num}: Independent provider {svc_code} shift has no ticked ADL services (Bathing, Dressing, Toileting, Transferring, Eating).",
                "At least 1 basic ADL ticked",
                "None ticked",
            )

        # 9. Near-duplicate line detection across other invoices
        for exl in existing_lines:
            if exl["invoice_number"].strip().upper() == inv_num.upper():
                continue
            if (
                exl["provider_name"].strip().lower() == provider.lower()
                and exl["client_id"].strip().upper() == client_id
                and str(exl["service_date"]).strip() == svc_date
                and str(exl["service_code"]).strip().upper() == svc_code
                and abs(float(exl["hours"]) - hours) < 0.01
                and abs(float(exl["billed_amount"]) - billed_amount) < 0.02
            ):
                add_line_issue(
                    "NEAR_DUPLICATE_LINE",
                    "WARNING",
                    f"Line {line_num}: Identical charge ({svc_date}, {svc_code}, {hours:.2f} hrs, ${billed_amount:.2f}) already billed on {exl['invoice_number']}.",
                    "Unique service charge",
                    f"Matches {exl['invoice_number']}",
                )
                break

        validated_lines.append(
            {
                "line_number": line_num,
                "service_date": svc_date,
                "start_time": start_time,
                "end_time": end_time,
                "caregiver_name": caregiver,
                "service_code": svc_code,
                "service_name": svc_name or svc_code,
                "services_ticked": services_ticked,
                "hours": hours,
                "billed_rate": billed_rate,
                "approved_rate": approved_rate,
                "billed_amount": billed_amount,
                "expected_amount": expected_amount,
                "line_status": line_severity,
                "line_issues": ", ".join(sorted(set(line_issues))),
            }
        )

    calculated_total = round(calculated_total, 2)
    approved_total = round(approved_total, 2)
    total_hours = round(total_hours, 2)

    # 9. Invoice total check
    if abs(calculated_total - billed_total) > 0.02:
        issues.append(
            {
                "line_number": None,
                "rule_code": "INVOICE_TOTAL_MISMATCH",
                "severity": "CRITICAL",
                "message": f"Sum of line items (${calculated_total:.2f}) does not match invoice total (${billed_total:.2f}).",
                "expected_value": f"${calculated_total:.2f}",
                "actual_value": f"${billed_total:.2f}",
            }
        )

    # 10. Weekly authorization hour cap check
    if auth:
        cap = float(auth["max_weekly_hours"])
        for wk, added_hrs in current_weekly_hours.items():
            if wk == "UNKNOWN":
                continue
            combined = round(existing_weekly_hours[wk] + added_hrs, 2)
            if combined > cap + 0.01:
                overage = round(combined - cap, 2)
                issues.append(
                    {
                        "line_number": None,
                        "rule_code": "AUTH_CAP_EXCEEDED",
                        "severity": "CRITICAL",
                        "message": (
                            f"Week of {wk}: client {client_id} reaches {combined:.2f} hrs "
                            f"({existing_weekly_hours[wk]:.2f} prior + {added_hrs:.2f} this bill), "
                            f"exceeding {cap:.2f} hr cap by {overage:.2f} hrs."
                        ),
                        "expected_value": f"<= {cap:.2f} hrs/wk",
                        "actual_value": f"{combined:.2f} hrs/wk",
                    }
                )

    # Determine final routing status
    rule_codes = {i["rule_code"] for i in issues}
    if not issues:
        status = "AUTO_APPROVED"
        summary = f"All checks passed ({total_hours:.2f} hrs, ${approved_total:.2f}). Ready for payment."
    elif rule_codes & REJECT_RULES:
        status = "REJECTED"
        top_codes = ", ".join(sorted(rule_codes))
        summary = f"Blocked ({len(issues)} issue{'s' if len(issues) != 1 else ''}): {top_codes}"
    else:
        status = "NEEDS_REVIEW"
        top_codes = ", ".join(sorted(rule_codes))
        summary = f"Flagged for review ({len(issues)} issue{'s' if len(issues) != 1 else ''}): {top_codes}"

    return {
        "status": status,
        "summary": summary,
        "calculated_total": calculated_total,
        "approved_total": approved_total,
        "total_hours": total_hours,
        "lines": validated_lines,
        "issues": issues,
    }
