# Home Care Accounts Payable Automation

A standalone **Home Care bill verification & data management app** built with **Python, Streamlit, SQLite, `pdfplumber`, `reportlab`, and `pypdfium2`**.

Designed for **Independent Providers (IP)** submitting scanned-style ADL timesheet bills (with tick marks for the **5 basic ADLs**: Bathing, Dressing, Toileting, Transferring, Eating) and **Home Care Agencies** submitting standard invoices.

> All data in this repository is **100% synthetic**—no real client or employer records are used.

## Sequential Workflow
1. **Upload Bill** — Upload PDF bills (Independent Provider timesheets or Agency invoices) or a CSV/Excel batch.
2. **Auto-Extract Data** — Automatically reads provider info, client ID, non-consecutive service dates, shift times, caregiver, service codes, **5-ADL tick marks**, hours, rates, and totals.
3. **Auto-Validate** — Flags errors automatically:
   - `LINE_MATH_ERROR` & `INVOICE_TOTAL_MISMATCH`
   - `RATE_MISMATCH` & `MISSING_RATE_CODE`
   - `AUTH_CAP_EXCEEDED` (weekly aggregation across invoices)
   - `AUTH_EXPIRED`, `MISSING_AUTHORIZATION`, & `UNAUTHORIZED_SERVICE`
   - `DUPLICATE_INVOICE` (exact) & `NEAR_DUPLICATE_LINE` (renamed/split bills)
   - `OVERLAPPING_SHIFT` & `SHIFT_DURATION_MISMATCH`
   - `MISSING_ADL_CHECKMARKS` (Independent Provider personal care proof-of-service check)
4. **Human Re-Verify & Save to Database** — Review the original bill image side-by-side with the **editable extracted table** (including all 5 ADL checkboxes), correct any mismatch if needed, and save the verified record directly to SQLite.
5. **Payees & Bank Info (Synced & Masked)** — Pre-synced provider/payee banking, routing/account, SSN/EIN, and W-9 profiles plus client beneficiary accounts (all sensitive IDs are synthetic and masked to the **last 4 digits only**). Automatically flags missing or unverified bank/W-9 profiles during validation and shows them inside the Human Re-Verify view.
6. **Single Client Payment (Individual Mode)** — Dedicated page to select **one client and one bill**, review synced payee bank/SSN details and the source PDF, execute an individual simulated payment with a confirmation reference, and download a **Payment Advice PDF**, CSV, or Excel file.
7. **Batch DB & Export (Grouped Mode)** — Separate page for viewing committed records together, exporting grouped payment batches as **CSV** or **Excel (`.xlsx`)**, and marking batches `PAID`.

## Quick Start

```bash
cd /Users/spinzz/.gemini/antigravity/scratch/homecare-ap-automation
.venv/bin/streamlit run app.py
```

### Run Automated Tests
```bash
.venv/bin/python -m unittest discover -s tests -v
```

### Re-generate Synthetic Bills & Seed Database
```bash
.venv/bin/python -m src.seed
```
Sample PDFs and a CSV upload template are generated in `data/sample_bills/`.
