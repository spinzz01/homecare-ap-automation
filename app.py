"""Streamlit Dashboard for Home Care Accounts Payable Verification & Data Management."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

import pandas as pd
import pypdfium2 as pdfium
import streamlit as st

from src.db import (
    DB_PATH,
    SAMPLE_BILLS_DIR,
    get_audit_log,
    get_authorizations,
    get_client_profile,
    get_client_profiles,
    get_invoice_detail,
    get_invoices,
    get_payee_by_provider,
    get_payee_profiles,
    get_rate_cards,
    init_db,
    mark_invoices_paid,
    pay_single_invoice,
    save_human_verified_invoice,
    save_validated_invoice,
    update_invoice_status,
    upsert_authorization,
    upsert_client_profile,
    upsert_payee_profile,
    upsert_rate_card,
)
from src.exporter import (
    build_payment_dataframe,
    export_csv_bytes,
    export_excel_bytes,
    export_payment_receipt_pdf,
    get_exportable_invoices,
)
from src.extractor import extract_invoice_from_pdf, extract_invoices_from_table_file
from src.seed import seed_demo_data
from src.validator import validate_invoice

st.set_page_config(
    page_title="Home Care AP Automation",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .status-badge {
        display: inline-block;
        padding: 3px 10px;
        border-radius: 999px;
        font-size: 0.78rem;
        font-weight: 600;
        letter-spacing: 0.02em;
    }
    .badge-AUTO_APPROVED, .badge-MANUALLY_APPROVED {
        background-color: #DEF7EC; color: #03543F;
    }
    .badge-NEEDS_REVIEW {
        background-color: #FEF3C7; color: #92400E;
    }
    .badge-REJECTED {
        background-color: #FDE8E8; color: #9B1C1C;
    }
    .badge-PAID {
        background-color: #E1EFFE; color: #1E429F;
    }
    .workflow-strip {
        display: flex;
        gap: 10px;
        margin: 8px 0 18px 0;
        flex-wrap: wrap;
    }
    .wf-step {
        flex: 1;
        min-width: 150px;
        padding: 10px 14px;
        border-radius: 8px;
        background: #F4F6F8;
        border: 1px solid #D9E2EC;
        color: #334E68;
        font-size: 0.85rem;
        line-height: 1.3;
    }
    .wf-step strong { display: block; font-size: 0.9rem; margin-bottom: 2px; }
    .wf-active {
        background: #E8F3EE;
        border: 1.5px solid #2C5242;
        color: #1D3B2F;
    }
    .wf-done {
        background: #F0FDF4;
        border: 1px solid #86EFAC;
        color: #166534;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def render_workflow_strip(active_step: int = 0) -> None:
    """Render the sequential 4-step bill lifecycle banner.

    active_step: 1=Upload, 2=Extract, 3=Validate, 4=Human Re-Verify & Save to DB, 0=Overview
    """
    steps = [
        (1, "Step 1 · Upload Bill", "PDF timesheet, agency bill, or CSV"),
        (2, "Step 2 · Auto-Extract", "Dates, hours, rates & 5 ADL ticks"),
        (3, "Step 3 · Auto-Validate", "Math, rate card, caps & duplicates"),
        (4, "Step 4 · Human Re-Verify", "Edit if needed & commit to database"),
    ]
    parts = ['<div class="workflow-strip">']
    for num, title, desc in steps:
        if active_step == 0:
            cls = "wf-step"
        elif num < active_step:
            cls = "wf-step wf-done"
        elif num == active_step:
            cls = "wf-step wf-active"
        else:
            cls = "wf-step"
        parts.append(f'<div class="{cls}"><strong>{title}</strong>{desc}</div>')
    parts.append("</div>")
    st.markdown("".join(parts), unsafe_allow_html=True)


def render_pdf_preview(pdf_path_str: str) -> None:
    """Render first page of a PDF invoice as a crisp image using pypdfium2."""
    p = Path(pdf_path_str) if pdf_path_str else None
    if not p or not p.exists() or p.suffix.lower() != ".pdf":
        st.info("No PDF preview available for this record (uploaded from spreadsheet or file moved).")
        return
    try:
        doc = pdfium.PdfDocument(str(p))
        page = doc[0]
        bitmap = page.render(scale=1.6)
        pil_image = bitmap.to_pil()
        st.image(pil_image, caption=f"Source document: {p.name}", width="stretch")
        doc.close()
    except Exception as exc:  # pragma: no cover - defensive UI fallback
        st.warning(f"Could not render PDF preview: {exc}")


def badge_html(status: str) -> str:
    label = status.replace("_", " ")
    return f'<span class="status-badge badge-{status}">{label}</span>'


def _tick_set(raw: str) -> set:
    return {t.strip().lower() for t in (raw or "").split(",") if t.strip()}


def ensure_initialized() -> None:
    init_db(DB_PATH, seed_refs=True)
    if not get_invoices(db_path=DB_PATH):
        seed_demo_data(DB_PATH, SAMPLE_BILLS_DIR, reset=False)


ensure_initialized()

# Sidebar navigation & controls
st.sidebar.title("Home Care AP")
st.sidebar.caption("Bill Verification & Data Management")

page = st.sidebar.radio(
    "Sequential Workflow",
    [
        "Overview",
        "1. Upload & Extract",
        "2. Human Re-Verify",
        "3. Rate Cards & Auths",
        "4. Payees & Bank Info",
        "5. Single Client Payment",
        "6. Batch DB & Export",
    ],
)

st.sidebar.divider()
reviewer_name = st.sidebar.text_input("Reviewer Name", value="AP Specialist")
gemini_key = st.sidebar.text_input(
    "Optional Gemini API Key (Flat Scans)",
    type="password",
    help="Optional hook for image-only scanned PDFs. Not required for the built-in sample bills or digital PDFs.",
)

st.sidebar.divider()
if st.sidebar.button("Reset Demo Data", width="stretch"):
    stats = seed_demo_data(DB_PATH, SAMPLE_BILLS_DIR, reset=True)
    st.session_state.pop("last_processed", None)
    st.sidebar.success(f"Re-seeded {stats['ingested']} synthetic bills.")
    st.rerun()

st.sidebar.caption(f"Database: `{DB_PATH.name}` · Synthetic data only")


# ============================================================
# PAGE 0: OVERVIEW
# ============================================================
if page == "Overview":
    st.title("Home Care Accounts Payable Automation")
    st.markdown(
        "Upload bills, automatically transfer all extracted fields (including **5-ADL tick marks** for Independent Providers) "
        "into the app, validate every rule, and finish with a quick **human re-verification** before committing to the database."
    )
    render_workflow_strip(active_step=0)

    all_invs = get_invoices(db_path=DB_PATH)
    total = len(all_invs)
    auto_ok = sum(1 for i in all_invs if i["status"] == "AUTO_APPROVED")
    man_ok = sum(1 for i in all_invs if i["status"] == "MANUALLY_APPROVED")
    paid = sum(1 for i in all_invs if i["status"] == "PAID")
    review = sum(1 for i in all_invs if i["status"] == "NEEDS_REVIEW")
    rejected = sum(1 for i in all_invs if i["status"] == "REJECTED")
    ip_count = sum(1 for i in all_invs if i.get("provider_type") == "INDEPENDENT")

    total_billed = sum(float(i["billed_total"]) for i in all_invs)
    ready_payout = sum(
        float(i["approved_total"])
        for i in all_invs
        if i["status"] in ("AUTO_APPROVED", "MANUALLY_APPROVED")
    )
    flagged_savings = sum(
        max(0.0, float(i["billed_total"]) - float(i["approved_total"]))
        for i in all_invs
        if i["status"] in ("NEEDS_REVIEW", "REJECTED")
    )
    auto_rate = ((auto_ok + paid) / total * 100.0) if total else 0.0

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Total Bills", total, f"{ip_count} Independent")
    c2.metric("Auto-Approval Rate", f"{auto_rate:.0f}%", f"{auto_ok} auto-approved")
    c3.metric("Needs Review", review, delta_color="inverse")
    c4.metric("Blocked / Rejected", rejected, delta_color="inverse")
    c5.metric("Verified for Payment", f"${ready_payout:,.2f}", f"of ${total_billed:,.2f} billed")

    st.divider()

    col_left, col_right = st.columns([1.2, 1])
    with col_left:
        st.subheader("Bills by Verification Stage")
        status_df = pd.DataFrame(
            [
                {"Status": "Auto Approved", "Count": auto_ok},
                {"Status": "Human Verified", "Count": man_ok},
                {"Status": "Paid", "Count": paid},
                {"Status": "Needs Review", "Count": review},
                {"Status": "Rejected", "Count": rejected},
            ]
        ).set_index("Status")
        st.bar_chart(status_df, color="#2C5242")

    with col_right:
        st.subheader("Top Auto-Detected Exceptions")
        issue_counts: Dict[str, int] = {}
        for inv in all_invs:
            det = get_invoice_detail(inv["id"], DB_PATH)
            if det:
                for iss in det["issues"]:
                    rc = iss["rule_code"]
                    issue_counts[rc] = issue_counts.get(rc, 0) + 1
        if issue_counts:
            iss_df = (
                pd.DataFrame([{"Rule": k, "Count": v} for k, v in issue_counts.items()])
                .sort_values("Count", ascending=False)
                .set_index("Rule")
            )
            st.bar_chart(iss_df, color="#C05621")
        else:
            st.success("No validation exceptions detected!")

    st.subheader("All Bills in Database")
    filter_opts = st.multiselect(
        "Filter by Status",
        ["AUTO_APPROVED", "NEEDS_REVIEW", "REJECTED", "MANUALLY_APPROVED", "PAID"],
        default=[],
    )
    filtered = [i for i in all_invs if not filter_opts or i["status"] in filter_opts]
    if filtered:
        table_df = pd.DataFrame(
            [
                {
                    "Invoice #": i["invoice_number"],
                    "Type": i.get("provider_type", "AGENCY"),
                    "Provider": i["provider_name"],
                    "Client": f"{i['client_id']} ({i['client_name']})",
                    "Period": f"{i['period_start']} to {i['period_end']}",
                    "Hours": round(float(i["total_hours"]), 2),
                    "Billed ($)": round(float(i["billed_total"]), 2),
                    "Approved ($)": round(float(i["approved_total"]), 2),
                    "Status": i["status"],
                    "Summary": i["validation_summary"],
                }
                for i in filtered
            ]
        )
        st.dataframe(table_df, width="stretch", hide_index=True)

    st.info(
        f"Estimated variance/overbilling flagged before payment: **${flagged_savings:,.2f}** (plus blocked unauthorized/duplicate hours)."
    )


# ============================================================
# PAGE 1: UPLOAD & EXTRACT (Sequential Steps 1 -> 2 -> 3)
# ============================================================
elif page == "1. Upload & Extract":
    st.title("Step 1–3: Upload, Auto-Extract & Validate")
    st.markdown(
        "Drop a **PDF bill / scanned-style Independent Provider ADL timesheet** or **CSV/Excel batch**. "
        "Below you'll see each stage sequentially: file upload, all extracted data transferred into the app, and automated validation results before final human re-verification."
    )
    render_workflow_strip(active_step=2)

    uploads = st.file_uploader(
        "Step 1 · Upload PDF, CSV, or Excel bill(s)",
        type=["pdf", "csv", "xlsx", "xls"],
        accept_multiple_files=True,
    )

    if uploads and st.button("Run Extraction & Validation Pipeline", type="primary"):
        processed_records: List[Dict[str, Any]] = []
        upload_dir = DB_PATH.parent / "uploads"
        upload_dir.mkdir(parents=True, exist_ok=True)

        for uf in uploads:
            save_path = upload_dir / uf.name
            save_path.write_bytes(uf.getbuffer())
            try:
                if save_path.suffix.lower() == ".pdf":
                    extracted = extract_invoice_from_pdf(save_path, gemini_api_key=gemini_key or None)
                    val = validate_invoice(extracted, DB_PATH)
                    inv_id = save_validated_invoice(extracted, val, DB_PATH, actor=reviewer_name)
                    processed_records.append({"file": uf.name, "id": inv_id, "extracted": extracted, "val": val})
                else:
                    inv_list = extract_invoices_from_table_file(save_path)
                    for extracted in inv_list:
                        val = validate_invoice(extracted, DB_PATH)
                        inv_id = save_validated_invoice(extracted, val, DB_PATH, actor=reviewer_name)
                        processed_records.append({"file": uf.name, "id": inv_id, "extracted": extracted, "val": val})
            except Exception as exc:
                st.error(f"Failed to process `{uf.name}`: {exc}")

        if processed_records:
            st.session_state["last_processed"] = processed_records

    # Show sequential breakdown of the most recently uploaded batch
    recent = st.session_state.get("last_processed", [])
    if recent:
        st.success(f"Processed {len(recent)} bill(s). Here is the exact sequential transfer:")
        for rec in recent:
            ext = rec["extracted"]
            val = rec["val"]
            with st.container(border=True):
                st.markdown(f"#### `{ext['invoice_number']}` — {ext['provider_name']} &nbsp; {badge_html(val['status'])}", unsafe_allow_html=True)

                st.markdown("**Step 1 · File Uploaded:** " + f"`{rec['file']}`")
                st.markdown("**Step 2 · All Extracted Data Transferred to App:**")
                h1, h2, h3, h4 = st.columns(4)
                h1.metric("Provider Type", ext.get("provider_type", "AGENCY"))
                h2.metric("Client", f"{ext['client_id']} · {ext['client_name']}")
                h3.metric("Service Period", f"{ext['period_start']} → {ext['period_end']}")
                h4.metric("Total Hours / Billed", f"{val['total_hours']:.2f} hrs · ${float(ext['billed_total']):,.2f}")

                lines_df = pd.DataFrame(
                    [
                        {
                            "#": l["line_number"],
                            "Date": l["service_date"],
                            "Time": f"{l['start_time']}-{l['end_time']}",
                            "Caregiver": l["caregiver_name"],
                            "Code": l["service_code"],
                            "ADLs Ticked": l.get("services_ticked") or "—",
                            "Hours": l["hours"],
                            "Billed Rate ($)": l["billed_rate"],
                            "Approved Rate ($)": l["approved_rate"],
                            "Billed Amt ($)": l["billed_amount"],
                            "Expected Amt ($)": l["expected_amount"],
                            "Line Check": l["line_status"],
                        }
                        for l in val["lines"]
                    ]
                )
                st.dataframe(lines_df, width="stretch", hide_index=True)

                st.markdown("**Step 3 · Automated Validation Result:**")
                if not val["issues"]:
                    st.success("All automated checks passed. Ready for final human re-verification or payment export.")
                else:
                    for iss in val["issues"]:
                        line_tag = f"Line {iss['line_number']}" if iss.get("line_number") else "Invoice"
                        txt = f"**[{iss['severity']} · {iss['rule_code']} · {line_tag}]** {iss['message']}"
                        if iss["severity"] == "CRITICAL":
                            st.error(txt)
                        else:
                            st.warning(txt)

                st.caption(
                    f"**Step 4 · Saved in database as record `#{rec['id']}`.** Open **2. Human Re-Verify** in the left sidebar to inspect side-by-side, edit any field if needed, and approve."
                )

    st.divider()
    st.subheader("Quick Test: Sample Upload Files")
    st.caption(
        "Download the CSV template below or upload any PDF from `data/sample_bills/` to watch every step run sequentially."
    )
    sample_csv = SAMPLE_BILLS_DIR / "sample_batch_upload.csv"
    if sample_csv.exists():
        st.download_button(
            "Download Sample CSV Batch Template (IP-2026-3001)",
            data=sample_csv.read_bytes(),
            file_name="sample_batch_upload.csv",
            mime="text/csv",
        )


# ============================================================
# PAGE 2: HUMAN RE-VERIFY (Side-by-Side Editable Final Check)
# ============================================================
elif page == "2. Human Re-Verify":
    st.title("Step 4: Human Re-Verification & Database Save")
    st.markdown(
        "Compare the **original bill on the left** against the **editable extracted data on the right**. "
        "Correct any hours, rates, dates, or **5-ADL tick marks** if needed, then save the verified record straight into the database."
    )
    render_workflow_strip(active_step=4)

    f1, f2 = st.columns(2)
    with f1:
        scope = st.radio(
            "Show bills:",
            ["Flagged Only (Needs Review / Rejected)", "All Bills in Database"],
            horizontal=True,
        )
    all_clients = sorted({f"{i['client_id']} — {i['client_name']}" for i in get_invoices(db_path=DB_PATH)})
    with f2:
        client_pick = st.selectbox("Filter by Client (optional)", ["All Clients"] + all_clients)

    statuses = ["NEEDS_REVIEW", "REJECTED"] if scope.startswith("Flagged") else None
    queue = get_invoices(statuses, DB_PATH)
    if client_pick != "All Clients":
        chosen_cid = client_pick.split(" — ", 1)[0]
        queue = [i for i in queue if i["client_id"] == chosen_cid]

    if not queue:
        st.success("All bills in this queue have been verified!")
    else:
        labels = {
            f"#{i['id']} · {i['invoice_number']} | {i['provider_name']} ({i.get('provider_type', 'AGENCY')}) — {i['status']}": i["id"]
            for i in queue
        }
        chosen_label = st.selectbox("Select Bill to Re-Verify", list(labels.keys()))
        inv_id = labels[chosen_label]
        detail = get_invoice_detail(inv_id, DB_PATH)

        if detail:
            st.markdown(
                f"### {detail['invoice_number']} — {detail['provider_name']} &nbsp;&nbsp; {badge_html(detail['status'])}",
                unsafe_allow_html=True,
            )
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Provider Type", detail.get("provider_type", "AGENCY"))
            m2.metric("Total Hours", f"{float(detail['total_hours']):.2f} hrs")
            m3.metric("Billed Total", f"${float(detail['billed_total']):,.2f}")
            m4.metric(
                "Approved Value",
                f"${float(detail['approved_total']):,.2f}",
                delta=f"${float(detail['approved_total']) - float(detail['billed_total']):,.2f}",
            )

            payee_info = get_payee_by_provider(detail["provider_name"], DB_PATH)
            client_info = get_client_profile(detail["client_id"], DB_PATH)
            with st.expander("Synced Payee Banking, Tax (SSN/EIN) & Client Account Details", expanded=True):
                p_col, c_col = st.columns(2)
                with p_col:
                    if payee_info:
                        st.markdown(
                            f"**Payee:** `{payee_info['payee_id']}` · {payee_info['legal_name']}  \n"
                            f"**{payee_info['tax_id_type']}:** `{payee_info['tax_id_masked']}` (W-9: **{payee_info['w9_status']}**)  \n"
                            f"**Bank:** {payee_info['bank_name']} ({payee_info['account_type']}) — **{payee_info['bank_status']}**  \n"
                            f"**Account / Routing:** `{payee_info['account_number_masked']}` / `{payee_info['routing_number_masked']}` · {payee_info['payment_method']} ({payee_info['payment_terms']})"
                        )
                    else:
                        st.warning(f"No synced banking/tax profile found for `{detail['provider_name']}`. Add one under **4. Payees & Bank Info**.")
                with c_col:
                    if client_info:
                        st.markdown(
                            f"**Client:** `{client_info['client_id']}` · {client_info['client_name']} (**{client_info['profile_status']}**)  \n"
                            f"**Beneficiary SSN:** `{client_info['beneficiary_ssn_masked']}` · **Member ID:** `{client_info['member_id_masked']}`  \n"
                            f"**Funding Program:** {client_info['funding_program']}  \n"
                            f"**Payer Account:** {client_info['payer_account_label']} (`{client_info['payer_bank_masked']}`)"
                        )
                    else:
                        st.info(f"No synced client profile found for `{detail['client_id']}`.")

            left_col, right_col = st.columns([0.95, 1.4])

            with left_col:
                st.subheader("Original Bill / Scanned Timesheet")
                render_pdf_preview(detail.get("file_path", ""))

            with right_col:
                st.subheader("Editable Extracted Data (Re-Verify Before Saving)")
                st.caption("Edit any cell or toggle the 5 ADL checkboxes (`Bath`, `Dress`, `Toil`, `Trans`, `Eat`) to fix extraction or billing discrepancies.")

                editor_rows = []
                for l in detail["lines"]:
                    ticks = _tick_set(l.get("services_ticked", ""))
                    editor_rows.append(
                        {
                            "Line": int(l["line_number"]),
                            "Date": l["service_date"],
                            "Start": l["start_time"],
                            "End": l["end_time"],
                            "Caregiver": l["caregiver_name"],
                            "Code": l["service_code"],
                            "Service": l["service_name"],
                            "Bath": "bathing" in ticks,
                            "Dress": "dressing" in ticks,
                            "Toil": "toileting" in ticks,
                            "Trans": "transferring" in ticks,
                            "Eat": "eating" in ticks,
                            "Hours": float(l["hours"]),
                            "Billed Rate": float(l["billed_rate"]),
                            "Line Amt": float(l["billed_amount"]),
                        }
                    )

                edited_df = st.data_editor(
                    pd.DataFrame(editor_rows),
                    key=f"editor_{inv_id}",
                    hide_index=True,
                    width="stretch",
                    disabled=["Line", "Service"],
                    column_config={
                        "Bath": st.column_config.CheckboxColumn("Bath", width="small"),
                        "Dress": st.column_config.CheckboxColumn("Dress", width="small"),
                        "Toil": st.column_config.CheckboxColumn("Toil", width="small"),
                        "Trans": st.column_config.CheckboxColumn("Trans", width="small"),
                        "Eat": st.column_config.CheckboxColumn("Eat", width="small"),
                        "Hours": st.column_config.NumberColumn("Hours", format="%.2f", min_value=0.0, step=0.5),
                        "Billed Rate": st.column_config.NumberColumn("Billed $", format="$%.2f", min_value=0.0, step=0.5),
                        "Line Amt": st.column_config.NumberColumn("Line Amt", format="$%.2f", min_value=0.0, step=0.5),
                    },
                )

                st.subheader("Automated Validation Findings")
                if not detail["issues"]:
                    st.success("All automated checks passed: math, rate card, authorization cap, dates, ADL ticks, and duplicate/overlap checks.")
                else:
                    for iss in detail["issues"]:
                        prefix = "CRITICAL" if iss["severity"] == "CRITICAL" else "WARNING"
                        line_tag = f"Line {iss['line_number']}" if iss.get("line_number") else "Invoice"
                        text = (
                            f"**[{prefix} · {iss['rule_code']} · {line_tag}]** {iss['message']} "
                            f"*(Expected: `{iss['expected_value']}` | Actual: `{iss['actual_value']}`)*"
                        )
                        if iss["severity"] == "CRITICAL":
                            st.error(text)
                        else:
                            st.warning(text)

                st.divider()
                st.subheader("Final Verification Decision")
                note = st.text_input("Verification Note / Correction Reason", value=detail.get("review_note") or "", key=f"note_{inv_id}")
                b1, b2, b3 = st.columns(3)
                if b1.button("Verify & Save to Database", key=f"app_{inv_id}", type="primary", width="stretch"):
                    updated_lines: List[Dict[str, Any]] = []
                    for _, row in edited_df.iterrows():
                        ticked_list = [
                            adl_name
                            for col_key, adl_name in [
                                ("Bath", "Bathing"),
                                ("Dress", "Dressing"),
                                ("Toil", "Toileting"),
                                ("Trans", "Transferring"),
                                ("Eat", "Eating"),
                            ]
                            if bool(row[col_key])
                        ]
                        updated_lines.append(
                            {
                                "line_number": int(row["Line"]),
                                "service_date": str(row["Date"]),
                                "start_time": str(row["Start"]),
                                "end_time": str(row["End"]),
                                "caregiver_name": str(row["Caregiver"]),
                                "service_code": str(row["Code"]),
                                "service_name": str(row["Service"]),
                                "services_ticked": ", ".join(ticked_list),
                                "hours": float(row["Hours"]),
                                "billed_rate": float(row["Billed Rate"]),
                                "billed_amount": float(row["Line Amt"]),
                            }
                        )
                    totals = save_human_verified_invoice(
                        invoice_id=inv_id,
                        edited_lines=updated_lines,
                        reviewer=reviewer_name,
                        note=note,
                        new_status="MANUALLY_APPROVED",
                        db_path=DB_PATH,
                    )
                    st.success(
                        f"Saved verified record to database ({totals['total_hours']:.2f} hrs, approved ${totals['approved_total']:,.2f})."
                    )
                    st.rerun()
                if b2.button("Keep Needs Review", key=f"rev_{inv_id}", width="stretch"):
                    update_invoice_status(inv_id, "NEEDS_REVIEW", reviewer_name, note, DB_PATH)
                    st.info("Kept in Needs Review.")
                    st.rerun()
                if b3.button("Reject Bill", key=f"rej_{inv_id}", width="stretch"):
                    update_invoice_status(inv_id, "REJECTED", reviewer_name, note, DB_PATH)
                    st.warning("Marked Rejected and logged in audit trail.")
                    st.rerun()


# ============================================================
# PAGE 3: RATE CARDS & AUTHORIZATIONS
# ============================================================
elif page == "3. Rate Cards & Auths":
    st.title("Master Rate Cards & Client Authorizations")

    tab1, tab2, tab3 = st.tabs(["Rate Card", "Client Authorizations", "Audit Trail"])

    with tab1:
        st.subheader("Approved Service Rates")
        rc_list = get_rate_cards(DB_PATH)
        st.dataframe(pd.DataFrame(rc_list), width="stretch", hide_index=True)
        with st.expander("Add or Update Service Rate"):
            with st.form("rc_form"):
                rc_code = st.text_input("Service Code", placeholder="e.g. PC-HOL")
                rc_name = st.text_input("Service Name", placeholder="e.g. Holiday Personal Care")
                rc_rate = st.number_input("Approved Hourly Rate ($)", min_value=1.0, value=30.0, step=0.5)
                rc_eff_from = st.text_input("Effective From (YYYY-MM-DD)", value="2026-01-01")
                rc_eff_to = st.text_input("Effective To (YYYY-MM-DD)", value="2026-12-31")
                rc_notes = st.text_input("Notes", value="")
                if st.form_submit_button("Save Rate Card Entry"):
                    if rc_code and rc_name:
                        upsert_rate_card(
                            {
                                "service_code": rc_code.strip().upper(),
                                "service_name": rc_name.strip(),
                                "approved_rate": float(rc_rate),
                                "unit": "hour",
                                "effective_from": rc_eff_from.strip(),
                                "effective_to": rc_eff_to.strip(),
                                "notes": rc_notes.strip(),
                            },
                            DB_PATH,
                        )
                        st.success(f"Saved {rc_code.upper()}.")
                        st.rerun()

    with tab2:
        st.subheader("Client Care Plan Authorizations")
        auth_list = get_authorizations(DB_PATH)
        st.dataframe(pd.DataFrame(auth_list), width="stretch", hide_index=True)
        with st.expander("Add or Update Client Authorization"):
            with st.form("auth_form"):
                a_id = st.text_input("Authorization ID", placeholder="e.g. AUTH-2026-0107")
                a_cid = st.text_input("Client ID", placeholder="e.g. C-107")
                a_cname = st.text_input("Client Name")
                a_cap = st.number_input("Max Weekly Hours", min_value=1.0, value=20.0, step=1.0)
                a_from = st.text_input("Valid From (YYYY-MM-DD)", value="2026-01-01")
                a_to = st.text_input("Valid To (YYYY-MM-DD)", value="2026-12-31")
                a_svcs = st.text_input("Approved Service Codes (comma-separated)", value="PC-100,CC-200")
                a_status = st.selectbox("Status", ["ACTIVE", "EXPIRED"])
                if st.form_submit_button("Save Authorization"):
                    if a_id and a_cid and a_cname:
                        upsert_authorization(
                            {
                                "auth_id": a_id.strip().upper(),
                                "client_id": a_cid.strip().upper(),
                                "client_name": a_cname.strip(),
                                "max_weekly_hours": float(a_cap),
                                "valid_from": a_from.strip(),
                                "valid_to": a_to.strip(),
                                "approved_services": a_svcs.strip().upper(),
                                "status": a_status,
                            },
                            DB_PATH,
                        )
                        st.success(f"Saved {a_id.upper()}.")
                        st.rerun()

    with tab3:
        st.subheader("Full System Audit Log")
        logs = get_audit_log(150, DB_PATH)
        if logs:
            st.dataframe(pd.DataFrame(logs), width="stretch", hide_index=True)
        else:
            st.info("No audit records yet.")


# ============================================================
# PAGE 4: SYNCED PAYEES, BANKING & CLIENT TAX PROFILES
# ============================================================
elif page == "4. Payees & Bank Info":
    st.title("Synced Payee Banking, Tax (SSN/EIN) & Client Accounts")
    st.markdown(
        "Pre-synced master profiles linking every **provider/payee receiving payment** and every **client beneficiary account** "
        "to masked bank routing/account details, SSN/EIN tax IDs, W-9 verification status, and funding accounts."
    )
    st.warning(
        "**Security Notice (Demo Mode):** All SSNs, EINs, routing numbers, and bank account numbers displayed here are **synthetic** "
        "and masked to the **last 4 digits only**. Any value submitted below is automatically masked before saving to SQLite. "
        "Never enter real SSNs or live bank account numbers into a prototype database."
    )

    payees = get_payee_profiles(DB_PATH)
    clients = get_client_profiles(DB_PATH)

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Synced Payees", len(payees))
    k2.metric("Bank Verified", sum(1 for p in payees if p["bank_status"] == "VERIFIED"))
    k3.metric("W-9 / Tax Verified", sum(1 for p in payees if p["w9_status"] == "VERIFIED"))
    k4.metric("Pending / On Hold", sum(1 for p in payees if p["bank_status"] != "VERIFIED" or p["w9_status"] != "VERIFIED"))

    ptab1, ptab2 = st.tabs(["Provider / Payee Bank & Tax Profiles", "Client / Beneficiary Profiles"])

    with ptab1:
        st.subheader("Where Payments Are Sent (Synced Payee Master)")
        payee_df = pd.DataFrame(
            [
                {
                    "Payee ID": p["payee_id"],
                    "Provider Name": p["provider_name"],
                    "Type": p["provider_type"],
                    "Legal Name": p["legal_name"],
                    "Tax Type": p["tax_id_type"],
                    "SSN / EIN (Masked)": p["tax_id_masked"],
                    "W-9": p["w9_status"],
                    "Method": p["payment_method"],
                    "Bank Name": p["bank_name"],
                    "Routing (Masked)": p["routing_number_masked"],
                    "Account (Masked)": p["account_number_masked"],
                    "Acct Type": p["account_type"],
                    "Terms": p["payment_terms"],
                    "Linked Clients": p["linked_client_ids"],
                    "Bank Status": p["bank_status"],
                    "Last Synced": p["last_synced_at"],
                }
                for p in payees
            ]
        )
        st.dataframe(payee_df, width="stretch", hide_index=True)

        with st.expander("Add or Update Payee Bank & Tax Profile (Auto-Masked)"):
            with st.form("payee_form"):
                fc1, fc2 = st.columns(2)
                with fc1:
                    py_id = st.text_input("Payee ID", placeholder="e.g. PAY-IP-207")
                    py_name = st.text_input("Provider Name (exact match on bill)", placeholder="e.g. Alex Rivera (IP)")
                    py_type = st.selectbox("Provider Type", ["INDEPENDENT", "AGENCY"])
                    py_legal = st.text_input("Legal Name")
                    py_tax_type = st.selectbox("Tax ID Type", ["SSN", "EIN"])
                    py_tax_raw = st.text_input("SSN / EIN (only last 4 stored)", type="password", placeholder="Synthetic digits only")
                    py_w9 = st.selectbox("W-9 Status", ["VERIFIED", "PENDING", "MISSING"])
                    py_email = st.text_input("Payout / Remittance Email", placeholder="name@example.com")
                with fc2:
                    py_method = st.selectbox("Payment Method", ["DIRECT_DEPOSIT", "ACH", "CHECK"])
                    py_bank = st.text_input("Bank Name", placeholder="e.g. Harbor National Bank")
                    py_routing_raw = st.text_input("Routing Number (only last 4 stored)", type="password", placeholder="Synthetic digits only")
                    py_acct_raw = st.text_input("Account Number (only last 4 stored)", type="password", placeholder="Synthetic digits only")
                    py_acct_type = st.selectbox("Account Type", ["Checking", "Savings", "Business Checking"])
                    py_terms = st.selectbox("Payment Terms", ["Net 15", "Net 30", "Net 45"])
                    py_clients = st.text_input("Linked Client IDs (comma-separated)", placeholder="e.g. C-101")
                    py_bank_status = st.selectbox("Bank Verification Status", ["VERIFIED", "PENDING_VERIFICATION", "ON_HOLD"])

                if st.form_submit_button("Save Masked Payee Profile"):
                    if py_id and py_name and py_legal and py_bank:
                        upsert_payee_profile(
                            {
                                "payee_id": py_id.strip().upper(),
                                "provider_name": py_name.strip(),
                                "provider_type": py_type,
                                "legal_name": py_legal.strip(),
                                "tax_id_type": py_tax_type,
                                "tax_id_masked": py_tax_raw.strip(),
                                "w9_status": py_w9,
                                "payment_method": py_method,
                                "bank_name": py_bank.strip(),
                                "routing_number_masked": py_routing_raw.strip(),
                                "account_number_masked": py_acct_raw.strip(),
                                "account_type": py_acct_type,
                                "payout_email": py_email.strip(),
                                "payment_terms": py_terms,
                                "linked_client_ids": py_clients.strip().upper(),
                                "bank_status": py_bank_status,
                                "sync_source": "Manual Entry (Masked)",
                            },
                            actor=reviewer_name,
                            db_path=DB_PATH,
                        )
                        st.success(f"Saved masked profile for {py_name.strip()}.")
                        st.rerun()
                    else:
                        st.error("Please fill in Payee ID, Provider Name, Legal Name, and Bank Name.")

    with ptab2:
        st.subheader("Synced Client / Beneficiary Payment Accounts")
        client_df = pd.DataFrame(
            [
                {
                    "Client ID": c["client_id"],
                    "Client Name": c["client_name"],
                    "Beneficiary SSN (Masked)": c["beneficiary_ssn_masked"],
                    "Member ID (Masked)": c["member_id_masked"],
                    "Funding Program": c["funding_program"],
                    "Payer Account Label": c["payer_account_label"],
                    "Payer Bank (Masked)": c["payer_bank_masked"],
                    "Contact Email": c["contact_email"],
                    "City / State": c["city_state"],
                    "Status": c["profile_status"],
                    "Last Synced": c["last_synced_at"],
                }
                for c in clients
            ]
        )
        st.dataframe(client_df, width="stretch", hide_index=True)

        with st.expander("Add or Update Client / Beneficiary Profile (Auto-Masked)"):
            with st.form("client_profile_form"):
                cc1, cc2 = st.columns(2)
                with cc1:
                    cl_id = st.text_input("Client ID", placeholder="e.g. C-107")
                    cl_name = st.text_input("Client Name")
                    cl_ssn_raw = st.text_input("Beneficiary SSN (only last 4 stored)", type="password", placeholder="Synthetic digits only")
                    cl_mbr_raw = st.text_input("Member / Medicaid ID (only last 4 stored)", type="password", placeholder="Synthetic digits only")
                    cl_email = st.text_input("Contact Email", placeholder="family@example.com")
                with cc2:
                    cl_prog = st.text_input("Funding Program", value="State Home Care Waiver")
                    cl_payer_label = st.text_input("Payer Account Label", value="County Care Escrow #1")
                    cl_payer_acct_raw = st.text_input("Payer Bank Account (only last 4 stored)", type="password", placeholder="Synthetic digits only")
                    cl_city = st.text_input("City, State", placeholder="Columbus, OH")
                    cl_status = st.selectbox("Profile Status", ["ACTIVE", "INACTIVE"])

                if st.form_submit_button("Save Masked Client Profile"):
                    if cl_id and cl_name:
                        upsert_client_profile(
                            {
                                "client_id": cl_id.strip().upper(),
                                "client_name": cl_name.strip(),
                                "beneficiary_ssn_masked": cl_ssn_raw.strip(),
                                "member_id_masked": cl_mbr_raw.strip(),
                                "funding_program": cl_prog.strip(),
                                "payer_bank_masked": cl_payer_acct_raw.strip(),
                                "payer_account_label": cl_payer_label.strip(),
                                "contact_email": cl_email.strip(),
                                "city_state": cl_city.strip(),
                                "profile_status": cl_status,
                                "sync_source": "Manual Entry (Masked)",
                            },
                            actor=reviewer_name,
                            db_path=DB_PATH,
                        )
                        st.success(f"Saved masked profile for {cl_id.upper()}.")
                        st.rerun()
                    else:
                        st.error("Please fill in Client ID and Client Name.")


# ============================================================
# PAGE 5: SINGLE CLIENT / SINGLE BILL PAYMENT (Separate Mode)
# ============================================================
elif page == "5. Single Client Payment":
    st.title("Single Client & Single Bill Payment")
    st.markdown(
        "Process **one client and one bill at a time**—inspect the synced client profile, payee bank/SSN details, "
        "original timesheet, and release an individual payment with a downloadable **Payment Advice PDF**. "
        "*(For grouped multi-bill payouts, use **6. Batch DB & Export**.)*"
    )
    st.info("**Demo Mode:** Payments executed here are simulated locally and recorded in SQLite—no real funds are transferred.")

    all_invs = get_invoices(db_path=DB_PATH)
    client_options = sorted({f"{i['client_id']} — {i['client_name']}" for i in all_invs})
    if not client_options:
        st.warning("No bills found in the database yet.")
    else:
        selected_client = st.selectbox("1. Select One Client", client_options)
        cid = selected_client.split(" — ", 1)[0]
        c_profile = get_client_profile(cid, DB_PATH)
        c_auths = [a for a in get_authorizations(DB_PATH) if a["client_id"] == cid]
        c_bills = [i for i in all_invs if i["client_id"] == cid]

        if c_profile:
            cc1, cc2, cc3, cc4 = st.columns(4)
            cc1.metric("Client ID", c_profile["client_id"], c_profile["profile_status"])
            cc2.metric("Beneficiary SSN", c_profile["beneficiary_ssn_masked"], c_profile["member_id_masked"])
            cc3.metric("Funding Program", c_profile["funding_program"], c_profile["payer_account_label"])
            cap_text = f"{c_auths[0]['max_weekly_hours']:.0f} hrs/wk" if c_auths else "No auth"
            cc4.metric("Weekly Hour Cap", cap_text, c_auths[0]["status"] if c_auths else "")

        st.divider()
        bill_labels = {
            f"#{b['id']} · {b['invoice_number']} | {b['provider_name']} | ${float(b['approved_total']):,.2f} — {b['status']}": b["id"]
            for b in c_bills
        }
        chosen_bill_label = st.selectbox(f"2. Select One Bill for {selected_client}", list(bill_labels.keys()))
        single_id = bill_labels[chosen_bill_label]
        detail = get_invoice_detail(single_id, DB_PATH)

        if detail:
            payee = get_payee_by_provider(detail["provider_name"], DB_PATH)
            left, right = st.columns([0.95, 1.35])

            with left:
                st.subheader("Source Bill Preview")
                render_pdf_preview(detail.get("file_path", ""))

            with right:
                st.markdown(
                    f"### {detail['invoice_number']} &nbsp; {badge_html(detail['status'])}",
                    unsafe_allow_html=True,
                )
                b_m1, b_m2, b_m3 = st.columns(3)
                b_m1.metric("Total Hours", f"{float(detail['total_hours']):.2f} hrs")
                b_m2.metric("Billed Total", f"${float(detail['billed_total']):,.2f}")
                b_m3.metric("Approved Payout", f"${float(detail['approved_total']):,.2f}")

                with st.container(border=True):
                    st.markdown("**Payee Bank & Tax Details (Destination of Payment)**")
                    if payee:
                        st.markdown(
                            f"- **Payee:** `{payee['payee_id']}` · {payee['legal_name']} ({payee['provider_type']})  \n"
                            f"- **{payee['tax_id_type']}:** `{payee['tax_id_masked']}` · **W-9:** `{payee['w9_status']}`  \n"
                            f"- **Bank:** {payee['bank_name']} ({payee['account_type']}) — **`{payee['bank_status']}`**  \n"
                            f"- **Account / Routing:** `{payee['account_number_masked']}` / `{payee['routing_number_masked']}` · {payee['payment_method']} ({payee['payment_terms']})"
                        )
                    else:
                        st.warning(f"No synced banking profile found for `{detail['provider_name']}`.")

                lines_df = pd.DataFrame(
                    [
                        {
                            "#": l["line_number"],
                            "Date": l["service_date"],
                            "Code": l["service_code"],
                            "ADLs Ticked": l.get("services_ticked") or "—",
                            "Hrs": l["hours"],
                            "Approved $": l["approved_rate"],
                            "Expected Amt": l["expected_amount"],
                            "Status": l["line_status"],
                        }
                        for l in detail["lines"]
                    ]
                )
                st.dataframe(lines_df, width="stretch", hide_index=True)

                st.divider()
                st.subheader("3. Execute Single-Bill Payment")
                status_now = detail["status"]

                if status_now == "PAID":
                    st.success(
                        f"Paid on **{detail.get('paid_at') or '—'}** · Confirmation Ref: **`{detail.get('payment_ref') or '—'}`** "
                        f"· Processed by {detail.get('reviewed_by') or '—'}"
                    )
                elif status_now in ("AUTO_APPROVED", "MANUALLY_APPROVED"):
                    bank_ok = bool(payee and payee["bank_status"] == "VERIFIED" and payee["w9_status"] == "VERIFIED")
                    if not bank_ok:
                        st.warning(
                            "Payee bank account or W-9 status is not verified yet. Check **4. Payees & Bank Info** before releasing funds."
                        )
                    custom_ref = st.text_input(
                        "Payment Reference (optional — auto-generated if left blank)",
                        placeholder="e.g. ACH-2026-C101-01",
                        key=f"sref_{single_id}",
                    )
                    if st.button(
                        f"Pay ${float(detail['approved_total']):,.2f} to {detail['provider_name']}",
                        type="primary",
                        disabled=not bank_ok,
                        width="stretch",
                        key=f"spay_{single_id}",
                    ):
                        receipt = pay_single_invoice(single_id, actor=reviewer_name, payment_ref=custom_ref, db_path=DB_PATH)
                        st.success(
                            f"Payment recorded! Ref: `{receipt['payment_ref']}` · "
                            f"${receipt['amount']:,.2f} → {receipt['bank_summary']}"
                        )
                        st.rerun()
                else:
                    st.warning(
                        f"This bill is currently **`{status_now}`**. Complete review & approval in **2. Human Re-Verify** before paying."
                    )

                # Single-bill downloads (always available for inspection / receipt)
                single_df = build_payment_dataframe([single_id], DB_PATH)
                dl1, dl2, dl3 = st.columns(3)
                dl1.download_button(
                    "Payment Advice PDF",
                    data=export_payment_receipt_pdf(single_id, DB_PATH),
                    file_name=f"payment_advice_{detail['invoice_number']}.pdf",
                    mime="application/pdf",
                    width="stretch",
                    key=f"spdf_{single_id}",
                )
                dl2.download_button(
                    "Single Bill CSV",
                    data=export_csv_bytes(single_df),
                    file_name=f"{detail['invoice_number']}_payment.csv",
                    mime="text/csv",
                    width="stretch",
                    key=f"scsv_{single_id}",
                )
                dl3.download_button(
                    "Single Bill Excel",
                    data=export_excel_bytes(single_df),
                    file_name=f"{detail['invoice_number']}_payment.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    width="stretch",
                    key=f"sxlsx_{single_id}",
                )


# ============================================================
# PAGE 6: GROUPED BATCH DATABASE & EXPORT (CSV / Excel)
# ============================================================
elif page == "6. Batch DB & Export":
    st.title("Grouped Batch Payment & Export")
    st.markdown(
        "Manage **multiple approved bills together as a group** with **masked synced banking & SSN/EIN fields**, "
        "ready to export as **CSV** or **Excel**. *(To pay one client/bill at a time, use **5. Single Client Payment**.)*"
    )

    exportable = get_exportable_invoices(DB_PATH)
    if not exportable:
        st.info("No approved invoices waiting for batch export right now.")
    else:
        ids = [i["id"] for i in exportable]
        df = build_payment_dataframe(ids, DB_PATH)
        unverified_bank = int(((df["Bank_Status"] != "VERIFIED") | (df["W9_Status"] != "VERIFIED")).sum())
        if unverified_bank > 0:
            st.warning(
                f"{unverified_bank} bill(s) in this batch have an unverified/missing bank account or W-9 tax profile. "
                "Review **4. Payees & Bank Info** before releasing payment."
            )
        st.metric("Verified & Ready to Pay (Batch)", f"{len(exportable)} bill(s)", f"${df['Approved_Pay_Amount'].sum():,.2f}")
        st.dataframe(df, width="stretch", hide_index=True)

        line_rows: List[Dict[str, Any]] = []
        for inv_id in ids:
            det = get_invoice_detail(inv_id, DB_PATH)
            if det:
                for l in det["lines"]:
                    line_rows.append(
                        {
                            "Invoice_Number": det["invoice_number"],
                            "Provider_Type": det.get("provider_type", "AGENCY"),
                            "Service_Date": l["service_date"],
                            "Caregiver": l["caregiver_name"],
                            "Service_Code": l["service_code"],
                            "ADLs_Ticked": l.get("services_ticked", ""),
                            "Hours": l["hours"],
                            "Approved_Rate": l["approved_rate"],
                            "Expected_Amount": l["expected_amount"],
                        }
                    )

        d1, d2 = st.columns(2)
        d1.download_button(
            "Download CSV Batch",
            data=export_csv_bytes(df),
            file_name="homecare_payment_batch.csv",
            mime="text/csv",
            width="stretch",
        )
        d2.download_button(
            "Download Excel Batch (.xlsx)",
            data=export_excel_bytes(df, line_rows),
            file_name="homecare_payment_batch.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            width="stretch",
        )

        st.divider()
        if st.button("Mark Verified Batch as PAID", type="primary"):
            cnt = mark_invoices_paid(ids, actor=reviewer_name, db_path=DB_PATH)
            st.success(f"Marked {cnt} bill(s) as PAID and logged in audit trail.")
            st.rerun()

    paid_invs = get_invoices(["PAID"], DB_PATH)
    if paid_invs:
        st.divider()
        st.subheader("Completed / Paid Records")
        paid_df = build_payment_dataframe([i["id"] for i in paid_invs], DB_PATH)
        st.dataframe(paid_df, width="stretch", hide_index=True)
