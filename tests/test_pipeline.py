"""End-to-end tests for synthetic PDF generation, extraction, and AP validation rules."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from src.db import (
    get_client_profiles,
    get_invoice_detail,
    get_invoices,
    get_payee_by_provider,
    get_payee_profiles,
    init_db,
    mask_sensitive,
    pay_single_invoice,
    save_human_verified_invoice,
    save_validated_invoice,
    upsert_payee_profile,
)
from src.exporter import build_payment_dataframe, export_payment_receipt_pdf
from src.extractor import extract_invoice_from_pdf, extract_invoices_from_table_file
from src.seed import seed_demo_data, write_sample_csv_template
from src.validator import validate_invoice


class TestHomeCareAPPipeline(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.tmpdir.name)
        self.db_path = self.tmp_path / "test_ap.db"
        self.bills_dir = self.tmp_path / "bills"

    def tearDown(self) -> None:
        self.tmpdir.cleanup()

    def test_seed_extraction_and_all_validation_rules(self) -> None:
        stats = seed_demo_data(db_path=self.db_path, bills_dir=self.bills_dir, reset=True)
        self.assertEqual(stats["generated"], 10)
        self.assertEqual(stats["ingested"], 10)
        self.assertEqual(stats["AUTO_APPROVED"], 5)
        self.assertEqual(stats["NEEDS_REVIEW"], 3)
        self.assertEqual(stats["REJECTED"], 2)

        invs = {i["invoice_number"]: i for i in get_invoices(db_path=self.db_path)}

        # Check IP ADL tick marks extracted on clean bill
        ip_clean = get_invoice_detail(invs["IP-2026-2001"]["id"], self.db_path)
        self.assertEqual(ip_clean["provider_type"], "INDEPENDENT")
        self.assertIn("Bathing", ip_clean["lines"][0]["services_ticked"])
        self.assertIn("Eating", ip_clean["lines"][0]["services_ticked"])
        # Non-consecutive dates check
        dates = [l["service_date"] for l in ip_clean["lines"]]
        self.assertEqual(dates, ["2026-12-02", "2026-12-07", "2026-12-12"])

        # Rate mismatch + unverified bank & W-9 on Carlos Rivera (IP)
        d_rate = get_invoice_detail(invs["IP-2026-2004"]["id"], self.db_path)
        codes_rate = {iss["rule_code"] for iss in d_rate["issues"]}
        self.assertIn("RATE_MISMATCH", codes_rate)
        self.assertIn("BANK_NOT_VERIFIED", codes_rate)
        self.assertIn("TAX_W9_PENDING", codes_rate)

        # Math error + missing ADL ticks
        d_math = get_invoice_detail(invs["IP-2026-2005"]["id"], self.db_path)
        codes_math = {iss["rule_code"] for iss in d_math["issues"]}
        self.assertIn("LINE_MATH_ERROR", codes_math)
        self.assertIn("INVOICE_TOTAL_MISMATCH", codes_math)
        self.assertIn("MISSING_ADL_CHECKMARKS", codes_math)

        # Near-duplicate line detection
        d_dup = get_invoice_detail(invs["IP-2026-2001-R"]["id"], self.db_path)
        codes_dup = {iss["rule_code"] for iss in d_dup["issues"]}
        self.assertIn("NEAR_DUPLICATE_LINE", codes_dup)

        # Weekly auth cap exceeded
        d_cap = get_invoice_detail(invs["IP-2026-2006"]["id"], self.db_path)
        codes_cap = {iss["rule_code"] for iss in d_cap["issues"]}
        self.assertIn("AUTH_CAP_EXCEEDED", codes_cap)

        # Expired authorization + overlapping caregiver shift
        d_exp = get_invoice_detail(invs["INV-2026-1003"]["id"], self.db_path)
        codes_exp = {iss["rule_code"] for iss in d_exp["issues"]}
        self.assertIn("AUTH_EXPIRED", codes_exp)
        self.assertIn("OVERLAPPING_SHIFT", codes_exp)

        # Exact duplicate re-submission check
        dup_extracted = extract_invoice_from_pdf(self.bills_dir / "IP-2026-2001.pdf")
        dup_val = validate_invoice(dup_extracted, self.db_path)
        self.assertEqual(dup_val["status"], "REJECTED")
        self.assertIn("DUPLICATE_INVOICE", {i["rule_code"] for i in dup_val["issues"]})

    def test_csv_batch_upload(self) -> None:
        init_db(self.db_path, seed_refs=True)
        csv_path = write_sample_csv_template(self.bills_dir)
        invs = extract_invoices_from_table_file(csv_path)
        self.assertEqual(len(invs), 1)
        val = validate_invoice(invs[0], self.db_path)
        self.assertEqual(val["status"], "AUTO_APPROVED")
        save_validated_invoice(invs[0], val, self.db_path)
        self.assertEqual(len(get_invoices(db_path=self.db_path)), 1)

    def test_human_reverification_edit_and_save(self) -> None:
        stats = seed_demo_data(db_path=self.db_path, bills_dir=self.bills_dir, reset=True)
        self.assertEqual(stats["ingested"], 10)
        invs = {i["invoice_number"]: i for i in get_invoices(db_path=self.db_path)}
        inv_id = invs["IP-2026-2005"]["id"]
        before = get_invoice_detail(inv_id, self.db_path)
        edited = []
        for line in before["lines"]:
            copy_line = dict(line)
            if copy_line["line_number"] == 1:
                copy_line["services_ticked"] = "Bathing, Dressing"
                copy_line["billed_amount"] = 142.50
            edited.append(copy_line)
        totals = save_human_verified_invoice(inv_id, edited, reviewer="AP Lead", note="Fixed ticks and math", db_path=self.db_path)
        self.assertAlmostEqual(totals["calculated_total"], 238.50, places=2)
        after = get_invoice_detail(inv_id, self.db_path)
        self.assertEqual(after["status"], "MANUALLY_APPROVED")
        self.assertEqual(after["lines"][0]["services_ticked"], "Bathing, Dressing")
        self.assertEqual(after["reviewed_by"], "AP Lead")

    def test_payee_and_client_profiles_are_masked(self) -> None:
        seed_demo_data(db_path=self.db_path, bills_dir=self.bills_dir, reset=True)
        self.assertEqual(len(get_payee_profiles(self.db_path)), 9)
        self.assertEqual(len(get_client_profiles(self.db_path)), 6)

        self.assertEqual(mask_sensitive("123-45-6789", "SSN"), "XXX-XX-6789")
        self.assertEqual(mask_sensitive("12-3456789", "EIN"), "XX-XXX6789")
        self.assertEqual(mask_sensitive("9876543210", "ACCOUNT"), "XXXXXX3210")

        # Upsert forces last-4 masking before DB write
        upsert_payee_profile(
            {
                "payee_id": "PAY-IP-299",
                "provider_name": "Test Caregiver (IP)",
                "provider_type": "INDEPENDENT",
                "legal_name": "Test Caregiver",
                "tax_id_type": "SSN",
                "tax_id_masked": "555-66-7788",
                "w9_status": "VERIFIED",
                "payment_method": "ACH",
                "bank_name": "Demo Bank",
                "routing_number_masked": "021000021",
                "account_number_masked": "111122223333",
                "account_type": "Checking",
                "payout_email": "test@example.com",
                "payment_terms": "Net 15",
                "linked_client_ids": "C-101",
                "bank_status": "VERIFIED",
                "sync_source": "Unit Test",
            },
            db_path=self.db_path,
        )
        saved = get_payee_by_provider("Test Caregiver (IP)", self.db_path)
        self.assertEqual(saved["tax_id_masked"], "XXX-XX-7788")
        self.assertEqual(saved["routing_number_masked"], "XXXXX0021")
        self.assertEqual(saved["account_number_masked"], "XXXXXX3333")

        # Verify payment batch export includes masked payee & client fields
        approved = get_invoices(["AUTO_APPROVED"], self.db_path)
        df = build_payment_dataframe([i["id"] for i in approved], self.db_path)
        for col in ("Payee_ID", "Tax_ID_Masked", "Account_Masked", "Bank_Status", "Client_SSN_Masked"):
            self.assertIn(col, df.columns)
            self.assertTrue((df[col] != "").all())

    def test_single_bill_payment_and_receipt_pdf(self) -> None:
        seed_demo_data(db_path=self.db_path, bills_dir=self.bills_dir, reset=True)
        invs = {i["invoice_number"]: i for i in get_invoices(db_path=self.db_path)}
        single_id = invs["IP-2026-2001"]["id"]

        receipt = pay_single_invoice(single_id, actor="AP Manager", payment_ref="ACH-TEST-001", db_path=self.db_path)
        self.assertEqual(receipt["payment_ref"], "ACH-TEST-001")
        self.assertAlmostEqual(receipt["amount"], 342.00, places=2)

        paid_detail = get_invoice_detail(single_id, self.db_path)
        self.assertEqual(paid_detail["status"], "PAID")
        self.assertEqual(paid_detail["payment_ref"], "ACH-TEST-001")
        self.assertIsNotNone(paid_detail["paid_at"])

        # Other approved bills must remain untouched (4 left out of 5)
        still_approved = get_invoices(["AUTO_APPROVED"], self.db_path)
        self.assertEqual(len(still_approved), 4)

        pdf_bytes = export_payment_receipt_pdf(single_id, self.db_path)
        self.assertTrue(pdf_bytes.startswith(b"%PDF"))
        self.assertGreater(len(pdf_bytes), 1000)

        # Unapproved bill cannot be paid directly
        unapproved_id = invs["IP-2026-2004"]["id"]
        with self.assertRaises(ValueError):
            pay_single_invoice(unapproved_id, actor="AP Manager", db_path=self.db_path)


if __name__ == "__main__":
    unittest.main()
