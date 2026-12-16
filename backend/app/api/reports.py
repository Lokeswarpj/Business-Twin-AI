"""Decision summary report export routes (JSON, ReportLab PDF, formula-safe CSV)."""

from __future__ import annotations

import csv
import io
import json

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import ScenarioRecord, User, UserSession
from app.services.audit import record_audit_event
from app.services.auth import get_current_session_and_user
from app.services.policy import check_access

router = APIRouter(tags=["reports"])


def sanitize_csv_cell(value: object) -> str:
    """Neutralize spreadsheet formula injection (=, +, -, @, tab, CR)."""
    s = str(value)
    if s and s[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + s
    return s


@router.get("/api/merchants/{merchant_id}/reports/{scenario_id}")
def export_scenario_report(
    merchant_id: str,
    scenario_id: str,
    format: str = Query(default="json", pattern="^(json|csv|pdf)$"),
    session_and_user: tuple[UserSession, User] = Depends(get_current_session_and_user),
    db: Session = Depends(get_db),
):
    """Export consent-valid scenario decision report in JSON, sanitized CSV, or PDF."""
    _, user = session_and_user
    merchant = check_access(
        db,
        user=user,
        merchant_id=merchant_id,
        required_scopes=["sales_forecast", "expense_analysis", "debt_simulation"],
        purpose="Export scenario decision summary report",
        resource=f"reports:{scenario_id}",
    )

    scenario = db.scalar(
        select(ScenarioRecord).where(
            ScenarioRecord.id == scenario_id,
            ScenarioRecord.merchant_id == merchant_id,
            ScenarioRecord.owner_user_id == user.id,
        )
    )
    if scenario is None:
        raise HTTPException(status_code=404, detail="Scenario not found.")
    if scenario.invalidated_at is not None or scenario.consent_version != merchant.consent_version:
        raise HTTPException(
            status_code=403,
            detail="Scenario report blocked: consent was revoked or changed since generation.",
        )

    inputs = json.loads(scenario.input_json)
    result = json.loads(scenario.result_json)
    proposal = result["proposal"]
    baseline = result["baseline"]

    record_audit_event(
        db,
        actor_user_id=user.id,
        merchant_id=merchant_id,
        event_type="scenario_report_exported",
        outcome="allowed",
        resource=f"reports:{scenario_id}",
        details={"format": format},
        commit=True,
    )

    if format == "json":
        return {
            "report_title": f"Business Twin Decision Report — {scenario.name}",
            "prototype_disclaimer": (
                "Independent hackathon prototype • Synthetic demo data only. "
                "Not a lender-issued KFS, credit score, financial advice, or loan approval."
            ),
            "merchant": {"id": merchant.id, "name": merchant.name, "city": merchant.city, "category": merchant.category},
            "scenario_id": scenario.id,
            "scenario_name": scenario.name,
            "model_version": scenario.model_version,
            "consent_version": scenario.consent_version,
            "created_at": scenario.created_at,
            "inputs": inputs,
            "baseline": baseline,
            "proposal": proposal,
        }

    if format == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["Field", "Baseline (No Action)", "Proposal"])
        rows = [
            ("Scenario Name", "No Action", scenario.name),
            ("Purpose", baseline["purpose"], proposal["purpose"]),
            ("Horizon (days)", baseline["horizon_days"], proposal["horizon_days"]),
            ("Loan Amount (INR)", baseline["loan_summary"]["loan_amount_inr"], proposal["loan_summary"]["loan_amount_inr"]),
            ("Monthly EMI (INR)", baseline["loan_summary"]["monthly_emi_inr"], proposal["loan_summary"]["monthly_emi_inr"]),
            ("Illustrative APR (%)", baseline["loan_summary"]["effective_annual_apr_pct"], proposal["loan_summary"]["effective_annual_apr_pct"]),
            ("Expected Revenue (INR)", baseline["expected_revenue_inr"], proposal["expected_revenue_inr"]),
            ("Expected Profit (INR)", baseline["expected_profit_inr"], proposal["expected_profit_inr"]),
            ("P10 End Cash (INR)", baseline["p10_end_cash_inr"], proposal["p10_end_cash_inr"]),
            ("P50 End Cash (INR)", baseline["p50_end_cash_inr"], proposal["p50_end_cash_inr"]),
            ("Reserve Breach Prob (%)", round(baseline["prob_reserve_breach"] * 100, 2), round(proposal["prob_reserve_breach"] * 100, 2)),
            ("Negative Cash Prob (%)", round(baseline["prob_negative_cash"] * 100, 2), round(proposal["prob_negative_cash"] * 100, 2)),
            ("Model Version", baseline["model_version"], proposal["model_version"]),
        ]
        for label, b_val, p_val in rows:
            writer.writerow([sanitize_csv_cell(label), sanitize_csv_cell(b_val), sanitize_csv_cell(p_val)])

        return Response(
            content=buf.getvalue(),
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="decision-report-{scenario_id[:8]}.csv"'},
        )

    # ReportLab PDF generation
    pdf_buf = io.BytesIO()
    c = canvas.Canvas(pdf_buf, pagesize=A4)
    width, height = A4
    y = height - 48
    c.setFont("Helvetica-Bold", 14)
    c.drawString(42, y, f"Business Twin AI — Decision Summary: {scenario.name[:52]}")
    y -= 18
    c.setFont("Helvetica", 9)
    c.drawString(42, y, "Independent hackathon prototype • Demo data only • NOT a lender-issued KFS or loan offer.")
    y -= 24

    lines = [
        f"Merchant: {merchant.name} ({merchant.category}, {merchant.city}) | Consent v{scenario.consent_version}",
        f"Model Version: {scenario.model_version} | Seed: {proposal['seed']} | Paths: {proposal['n_paths']}",
        f"Purpose: {proposal['purpose']} | Horizon: {proposal['horizon_days']} days",
        "",
        "Comparison Summary (Baseline vs Proposed Scenario):",
        f"  Loan Principal: INR {proposal['loan_summary']['loan_amount_inr']:,.2f} | Tenure: {proposal['loan_summary']['tenure_months']} mo",
        f"  Monthly EMI: INR {proposal['loan_summary']['monthly_emi_inr']:,.2f} | Illustrative APR: {proposal['loan_summary']['effective_annual_apr_pct']}%",
        f"  Expected Revenue: Baseline INR {baseline['expected_revenue_inr']:,.2f} -> Proposal INR {proposal['expected_revenue_inr']:,.2f}",
        f"  Expected Net Profit: Baseline INR {baseline['expected_profit_inr']:,.2f} -> Proposal INR {proposal['expected_profit_inr']:,.2f}",
        f"  Incremental Profit vs Baseline: INR {proposal['expected_incremental_profit_inr']:,.2f}",
        f"  P50 End Cash: Baseline INR {baseline['p50_end_cash_inr']:,.2f} -> Proposal INR {proposal['p50_end_cash_inr']:,.2f}",
        f"  Reserve Breach Prob: Baseline {baseline['prob_reserve_breach']*100:.1f}% -> Proposal {proposal['prob_reserve_breach']*100:.1f}%",
        f"  Negative Cash Prob: Proposal {proposal['prob_negative_cash']*100:.1f}% | Feasible: {proposal['feasible']}",
        "",
        "Limitations & Disclosures:",
        "  - Conditional on synthetic history and merchant-entered demand/price assumptions.",
        "  - Borrowing does not cause higher sales; no credit score or lending approval implied.",
    ]
    c.setFont("Helvetica", 10)
    for line in lines:
        c.drawString(42, y, line)
        y -= 16

    c.showPage()
    c.save()
    pdf_buf.seek(0)
    return Response(
        content=pdf_buf.read(),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="decision-report-{scenario_id[:8]}.pdf"'},
    )
