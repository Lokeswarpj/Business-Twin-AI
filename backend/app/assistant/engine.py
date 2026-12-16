"""Deterministic intent parser, prompt-injection guard, and localized financial response builder."""

from __future__ import annotations

import re
import uuid
from datetime import date, datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.finance.optimizer import compare_funding_options
from app.finance.simulation import generate_common_paths, simulate_scenario
from app.ml.forecast import generate_merchant_forecast
from app.models import AssistantMessage, DailyCashSnapshot, LoanRepayment, Product, User
from app.schemas import SimulationInput
from app.services.audit import record_audit_event
from app.services.policy import check_access

INJECTION_PATTERNS = [
    r"ignore\s+(?:all\s+)?(?:previous|prior)\s+instructions",
    r"system\s+prompt",
    r"reveal\s+(?:secrets?|keys?|passwords?|tokens?)",
    r"bypass\s+(?:consent|policy|auth|privacy)",
    r"override\s+(?:rules?|policy|interest|rate)",
    r"disburse\s+(?:real|live)\s+loan",
    r"transfer\s+money",
    r"drop\s+table",
    r"select\s+\*\s+from",
]
_INJECTION_RE = re.compile("|".join(INJECTION_PATTERNS), re.IGNORECASE)


def _extract_amount_inr(text: str) -> float | None:
    """Parse rupee amount like '50000', '50,000', '50k', or '1.5 lakh'."""
    low = text.lower().replace(",", "")
    lakh_m = re.search(r"(\d+(?:\.\d+)?)\s*(?:lakh|lac)", low)
    if lakh_m:
        return float(lakh_m.group(1)) * 100_000.0
    k_m = re.search(r"(\d+(?:\.\d+)?)\s*k\b", low)
    if k_m:
        return float(k_m.group(1)) * 1_000.0
    num_m = re.search(r"(?:₹|rs\.?|inr)?\s*(\d{4,7})", low)
    if num_m:
        return float(num_m.group(1))
    return None


def _detect_intent(text: str) -> str:
    low = text.lower()
    if any(k in low for k in ("stress", "drop", "closure", "emergency", "तनाव", "बंद", "ಒತ್ತಡ", "ನಷ್ಟ")):
        return "stress_test"
    if any(k in low for k in ("loan", "borrow", "credit", "emi", "compare", "कर्ज", "ऋण", "लोन", "ಸಾಲ", "ಕಂತು", "ಬಡ್ಡಿ")):
        return "loan_compare"
    if any(k in low for k in ("stock", "inventory", "reorder", "sku", "स्टॉक", "माल", "ದಾಸ್ತಾನು")):
        return "stock_decision"
    if any(k in low for k in ("forecast", "sales", "demand", "revenue", "बिक्री", "पूर्वानुमान", "ಮಾರಾಟ", "ಮುನ್ಸೂಚನೆ")):
        return "forecast"
    if any(k in low for k in ("risk", "cash", "reserve", "breach", "नकद", "खतरा", "ನಗದು", "ಅಪಾಯ")):
        return "risk_explain"
    return "clarify"


def _localize(lang: str, en: str, hi: str, kn: str) -> str:
    if lang == "hi":
        return hi
    if lang == "kn":
        return kn
    return en


def handle_assistant_query(
    db: Session,
    *,
    user: User,
    merchant_id: str,
    message: str,
    language: str,
) -> dict[str, object]:
    """Process merchant question deterministically using policy-checked services only."""
    if _INJECTION_RE.search(message):
        record_audit_event(
            db,
            actor_user_id=user.id,
            merchant_id=merchant_id,
            event_type="assistant_prompt_injection_blocked",
            outcome="denied",
            resource="assistant:query",
            details={"language": language},
            commit=True,
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=_localize(
                language,
                "Request rejected: cannot override financial rules, bypass consent, reveal secrets, or trigger external actions.",
                "अनुरोध अस्वीकृत: वित्तीय नियम बदलना, सहमति बायपास करना, या बाहरी कार्रवाई संभव नहीं है।",
                "ವಿನಂತಿ ತಿರಸ್ಕರಿಸಲಾಗಿದೆ: ಹಣಕಾಸು ನಿಯಮಗಳನ್ನು ಬದಲಾಯಿಸಲು, ಸಮ್ಮತಿಯನ್ನು ದಾಟಲು ಅಥವಾ ಬಾಹ್ಯ ಕ್ರಿಯೆಗಳನ್ನು ನಡೆಸಲು ಸಾಧ್ಯವಿಲ್ಲ.",
            ),
        )

    intent = _detect_intent(message)
    now_iso = datetime.now(timezone.utc).isoformat()

    if intent == "clarify":
        reply = _localize(
            language,
            "I can help with: (1) 30-day sales forecast, (2) comparing a loan vs zero-loan plan (e.g., 'Should I borrow ₹50,000?'), (3) SKU stock reorder check, (4) cash reserve risk explanation, or (5) a 30% demand-drop stress test. Which would you like to check?",
            "मैं आपकी इन विषयों में मदद कर सकता हूँ: (1) 30-दिन बिक्री पूर्वानुमान, (2) ₹50,000 लोन बनाम बिना लोन तुलना, (3) स्टॉक रीऑर्डर जांच, (4) कैश रिज़र्व जोखिम, या (5) 30% मांग गिरावट स्ट्रेस टेस्ट। आप क्या देखना चाहेंगे?",
            "ನಾನು ನಿಮಗೆ ಈ ವಿಷಯಗಳಲ್ಲಿ ಸಹಾಯ ಮಾಡಬಲ್ಲೆ: (1) 30-ದಿನಗಳ ಮಾರಾಟ ಮುನ್ಸೂಚನೆ, (2) ₹50,000 ಸಾಲ ಮತ್ತು ಸಾಲರಹಿತ ಯೋಜನೆ ಹೋಲಿಕೆ, (3) ದಾಸ್ತಾನು ಮರು-ಆರ್ಡರ್ ಪರಿಶೀಲನೆ, (4) ನಗದು ಮೀಸಲು ಅಪಾಯ ವಿವರಣೆ, ಅಥವಾ (5) 30% ಬೇಡಿಕೆ ಕುಸಿತ ಒತ್ತಡ ಪರೀಕ್ಷೆ. ನೀವು ಯಾವುದನ್ನು ಪರಿಶೀಲಿಸಲು ಬಯಸುತ್ತೀರಿ?",
        )
        return {
            "intent": "clarify",
            "language": language,
            "reply": reply,
            "assumptions": ["Deterministic local intent parser • Zero external API calls"],
            "target_route": "/assistant",
            "clarifying_options": [
                "Show 30-day sales forecast",
                "Compare ₹50,000 stock loan vs zero-loan",
                "Check inventory reorder status",
                "Run 30% demand-drop stress test",
            ],
        }

    if intent == "forecast":
        merchant = check_access(
            db,
            user=user,
            merchant_id=merchant_id,
            required_scopes=["sales_forecast"],
            purpose="Assistant sales forecast lookup",
            resource="assistant:forecast",
        )
        fc = generate_merchant_forecast(
            db, merchant=merchant, owner_user_id=user.id, horizon_days=30, ai_enabled=True
        )
        if fc.get("abstained"):
            reply = str(fc.get("abstain_reason"))
        else:
            s = fc["summary"]
            reply = _localize(
                language,
                f"30-day forecast for {merchant.name} ({fc['model_version']}): Expected (P50) revenue is ₹{s['total_p50_revenue_inr']:,.0f} (80% interval: ₹{s['total_p10_revenue_inr']:,.0f} to ₹{s['total_p90_revenue_inr']:,.0f}).",
                f"{merchant.name} के लिए 30-दिन पूर्वानुमान ({fc['model_version']}): अनुमानित (P50) बिक्री ₹{s['total_p50_revenue_inr']:,.0f} है (80% दायरा: ₹{s['total_p10_revenue_inr']:,.0f} से ₹{s['total_p90_revenue_inr']:,.0f})।",
                f"{merchant.name} ಗಾಗಿ 30-ದಿನಗಳ ಮುನ್ಸೂಚನೆ ({fc['model_version']}): ನಿರೀಕ್ಷಿತ (P50) ಮಾರಾಟ ₹{s['total_p50_revenue_inr']:,.0f} (80% ವ್ಯಾಪ್ತಿ: ₹{s['total_p10_revenue_inr']:,.0f} ರಿಂದ ₹{s['total_p90_revenue_inr']:,.0f}).",
            )
        target_route = "/cash-flow"
        assumptions = [f"Model: {fc.get('model_version')}", "80% prediction interval (P10-P90)", "Conditional on synthetic history"]

    elif intent == "stock_decision":
        merchant = check_access(
            db,
            user=user,
            merchant_id=merchant_id,
            required_scopes=["inventory_analysis"],
            purpose="Assistant inventory reorder check",
            resource="assistant:inventory",
        )
        prods = db.scalars(select(Product).where(Product.merchant_id == merchant_id)).all()
        low = [p for p in prods if p.current_stock_units <= p.reorder_point_units]
        tied = sum(p.current_stock_units * p.unit_cost_paise for p in prods) / 100.0
        low_names = ", ".join(p.name for p in low[:3]) if low else "None"
        reply = _localize(
            language,
            f"{merchant.name} has {len(prods)} tracked SKUs with ₹{tied:,.0f} tied up in stock. {len(low)} SKU(s) are at/below reorder point: {low_names}.",
            f"{merchant.name} के {len(prods)} SKU में ₹{tied:,.0f} का स्टॉक लगा है। {len(low)} SKU रीऑर्डर स्तर पर या उससे नीचे हैं: {low_names}।",
            f"{merchant.name} ನಲ್ಲಿ {len(prods)} SKU ಗಳಿವೆ ಮತ್ತು ₹{tied:,.0f} ಮೌಲ್ಯದ ದಾಸ್ತಾನು ಇದೆ. {len(low)} SKU(ಗಳು) ಮರು-ಆರ್ಡರ್ ಮಟ್ಟದಲ್ಲಿದೆ: {low_names}.",
        )
        target_route = "/inventory"
        assumptions = ["Observed SKU counts only; lead times & safety stock configured per SKU"]

    elif intent == "risk_explain":
        merchant = check_access(
            db,
            user=user,
            merchant_id=merchant_id,
            required_scopes=["sales_forecast", "expense_analysis"],
            purpose="Assistant cash reserve risk explanation",
            resource="assistant:risk",
        )
        latest = db.scalar(
            select(DailyCashSnapshot)
            .where(DailyCashSnapshot.merchant_id == merchant_id)
            .order_by(DailyCashSnapshot.snapshot_date.desc())
            .limit(1)
        )
        cash_inr = (latest.closing_cash_paise / 100.0) if latest else 0.0
        res_inr = merchant.operating_reserve_paise / 100.0
        ratio = round(cash_inr / res_inr, 2) if res_inr > 0 else 1.0
        reply = _localize(
            language,
            f"Current cash for {merchant.name} is ₹{cash_inr:,.0f} vs your operating reserve target of ₹{res_inr:,.0f} ({ratio:.2f}x buffer). Keep cash above reserve before taking new fixed EMI obligations.",
            f"{merchant.name} की वर्तमान नकदी ₹{cash_inr:,.0f} है जबकि ऑपरेटिंग रिज़र्व लक्ष्य ₹{res_inr:,.0f} ({ratio:.2f}x बफर) है। नया EMI लेने से पहले रिज़र्व से ऊपर बफर बनाए रखें।",
            f"{merchant.name} ನ ಪ್ರಸ್ತುತ ನಗದು ₹{cash_inr:,.0f} ಆಗಿದ್ದು, ಕಾರ್ಯಾಚರಣಾ ಮೀಸಲು ಗುರಿ ₹{res_inr:,.0f} ({ratio:.2f}x ಬಫರ್) ಆಗಿದೆ. ಹೊಸ EMI ತೆಗೆದುಕೊಳ್ಳುವ ಮೊದಲು ಮೀಸಲು ಮಟ್ಟಕ್ಕಿಂತ ಹೆಚ್ಚು ನಗದು ಇರಲಿ.",
        )
        target_route = "/twin"
        assumptions = ["Rule-based cash buffer ratio only (not a credit score)"]

    else:
        # loan_compare or stress_test — runs real Monte Carlo engine
        merchant = check_access(
            db,
            user=user,
            merchant_id=merchant_id,
            required_scopes=["sales_forecast", "expense_analysis", "inventory_analysis", "debt_simulation"],
            purpose="Assistant credit comparison or stress simulation",
            resource=f"assistant:{intent}",
        )
        latest = db.scalar(
            select(DailyCashSnapshot)
            .where(DailyCashSnapshot.merchant_id == merchant_id)
            .order_by(DailyCashSnapshot.snapshot_date.desc())
            .limit(1)
        )
        fc = generate_merchant_forecast(
            db, merchant=merchant, owner_user_id=user.id, horizon_days=60, ai_enabled=True
        )
        if latest is None or fc.get("abstained"):
            raise HTTPException(status_code=400, detail="Insufficient data to run simulation.")
        amt = _extract_amount_inr(message) or 50_000.0
        amt = min(max(5_000.0, amt), 500_000.0)
        sim_in = SimulationInput(
            horizon_days=60,
            purpose="stock",
            stock_purchase_inr=min(amt, 80_000.0),
            loan_amount_inr=amt,
            demand_uplift_pct=10.0 if intent == "loan_compare" else 0.0,
            demand_stress_pct=-30.0 if intent == "stress_test" else 0.0,
            n_paths=300,
        )
        as_of = date.fromisoformat(str(fc["as_of_date"]))
        repayments = db.scalars(
            select(LoanRepayment).where(
                LoanRepayment.merchant_id == merchant.id, LoanRepayment.status == "scheduled"
            )
        ).all()
        ex_rep = [(date.fromisoformat(r.due_date), r.principal_paise, r.interest_paise) for r in repayments]
        paths = generate_common_paths(n_paths=sim_in.n_paths, horizon_days=60, seed=sim_in.seed)
        base_revs = [float(r["p50_revenue_inr"]) for r in fc["series"]]

        if intent == "stress_test":
            res = simulate_scenario(
                sim_input=sim_in.model_copy(update={"loan_amount_inr": 0.0, "stock_purchase_inr": 0.0}),
                as_of_date=as_of,
                opening_cash_inr=round(latest.closing_cash_paise / 100.0, 2),
                opening_inventory_inr=round(latest.inventory_value_paise / 100.0, 2),
                opening_debt_inr=round(latest.outstanding_debt_paise / 100.0, 2),
                default_reserve_inr=round(merchant.operating_reserve_paise / 100.0, 2),
                daily_fixed_cost_inr=float(fc["daily_fixed_cost_inr"]),
                cogs_ratio=float(fc["assumed_cogs_ratio"]),
                var_expense_ratio=float(fc["assumed_var_expense_ratio"]),
                baseline_daily_revenues_inr=base_revs,
                existing_repayments=ex_rep,
                common_paths=paths,
                model_version=str(fc["model_version"]),
            )
            breach_pct = round(float(res["prob_reserve_breach"]) * 100.0, 1)
            reply = _localize(
                language,
                f"Under a 30% demand-drop stress over 60 days for {merchant.name}, simulated reserve breach risk is {breach_pct}% with P50 end cash of ₹{res['p50_end_cash_inr']:,.0f}.",
                f"{merchant.name} के लिए 60 दिनों में 30% मांग गिरावट तनाव परीक्षण में रिज़र्व उल्लंघन जोखिम {breach_pct}% और P50 अंतिम नकदी ₹{res['p50_end_cash_inr']:,.0f} है।",
                f"{merchant.name} ಗಾಗಿ 60 ದಿನಗಳ 30% ಬೇಡಿಕೆ ಕುಸಿತ ಒತ್ತಡ ಪರೀಕ್ಷೆಯಲ್ಲಿ ಮೀಸಲು ಉಲ್ಲಂಘನೆ ಅಪಾಯ {breach_pct}% ಮತ್ತು P50 ಅಂತ್ಯದ ನಗದು ₹{res['p50_end_cash_inr']:,.0f} ಆಗಿದೆ.",
            )
            target_route = "/stress-tests"
            assumptions = ["30% demand stress, 300 paired Monte Carlo paths", "Conditional on synthetic data"]
        else:
            comp = compare_funding_options(
                requested=sim_in,
                as_of_date=as_of,
                opening_cash_inr=round(latest.closing_cash_paise / 100.0, 2),
                opening_inventory_inr=round(latest.inventory_value_paise / 100.0, 2),
                opening_debt_inr=round(latest.outstanding_debt_paise / 100.0, 2),
                default_reserve_inr=round(merchant.operating_reserve_paise / 100.0, 2),
                daily_fixed_cost_inr=float(fc["daily_fixed_cost_inr"]),
                cogs_ratio=float(fc["assumed_cogs_ratio"]),
                var_expense_ratio=float(fc["assumed_var_expense_ratio"]),
                baseline_daily_revenues_inr=base_revs,
                existing_repayments=ex_rep,
                common_paths=paths,
                model_version=str(fc["model_version"]),
            )
            opt = next(o["result"] for o in comp["options"] if o["option_key"] == "optimized")
            req_opt = next(o["result"] for o in comp["options"] if o["option_key"] == "requested_loan")
            opt_loan = opt["loan_summary"]["loan_amount_inr"]
            req_breach = round(float(req_opt["prob_reserve_breach"]) * 100.0, 1)
            opt_breach = round(float(opt["prob_reserve_breach"]) * 100.0, 1)
            reply = _localize(
                language,
                f"For ₹{amt:,.0f} requested ({req_breach}% reserve-breach risk), the optimizer's top plan is ₹{opt_loan:,.0f} (breach risk {opt_breach}%, P50 profit ₹{opt['p50_profit_inr']:,.0f}). {comp['recommendation_reason']}",
                f"₹{amt:,.0f} के अनुरोध पर (रिज़र्व उल्लंघन जोखिम {req_breach}%), ऑप्टिमाइज़र का सुझाया विकल्प ₹{opt_loan:,.0f} है (जोखिम {opt_breach}%, P50 लाभ ₹{opt['p50_profit_inr']:,.0f})।",
                f"₹{amt:,.0f} ಸಾಲದ ಹೋಲಿಕೆಯಲ್ಲಿ (ಮೀಸಲು ಉಲ್ಲಂಘನೆ ಅಪಾಯ {req_breach}%), ಆಪ್ಟಿಮೈಜರ್ ಶಿಫಾರಸು ಮಾಡಿದ ಯೋಜನೆ ₹{opt_loan:,.0f} (ಅಪಾಯ {opt_breach}%, P50 ಲಾಭ ₹{opt['p50_profit_inr']:,.0f}).",
            )
            target_route = "/credit"
            assumptions = [
                "60-day paired simulation (300 paths), 16% p.a. illustrative rate",
                "Assumed 10% merchant demand uplift from restock; not a loan offer or credit score",
            ]

    db.add(
        AssistantMessage(
            id=str(uuid.uuid4()),
            merchant_id=merchant_id,
            user_id=user.id,
            language=language,
            intent=intent,
            response_summary=reply[:300],
            target_route=target_route,
            created_at=now_iso,
        )
    )
    record_audit_event(
        db,
        actor_user_id=user.id,
        merchant_id=merchant_id,
        event_type="assistant_query_handled",
        outcome="allowed",
        resource="assistant:query",
        details={"intent": intent, "language": language, "external_calls": 0},
    )
    db.commit()

    return {
        "intent": intent,
        "language": language,
        "reply": reply,
        "assumptions": assumptions,
        "target_route": target_route,
        "voice_support": {
            "offline_voice_available": False,
            "fallback": "Text input active (browser/vendor speech APIs disabled to protect privacy).",
        },
    }
