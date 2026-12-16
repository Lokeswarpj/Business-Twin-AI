"""Seed database with demo users, multilingual DPDP consent notices, 60 synthetic merchants, and sample CSVs."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone

from sqlalchemy import delete, select

from app.config import BACKEND_DIR, get_settings
from app.data.generator import generate_synthetic_dataset
from app.db import SessionLocal
from app.migrate import apply_migrations
from app.models import (
    AuditEvent,
    ConsentEvent,
    ConsentNotice,
    DailyCashSnapshot,
    DailySale,
    EffectiveConsent,
    Expense,
    ForecastRecord,
    ImportBatch,
    InventoryLot,
    JobRun,
    Loan,
    LoanRepayment,
    Merchant,
    MerchantMembership,
    MockHandoff,
    Product,
    Purchase,
    RightsRequest,
    ScenarioRecord,
    User,
    UserSession,
)
from app.services.auth import hash_password
from app.services.crypto import encrypt_payload
from app.services.policy import SCOPE_PURPOSES, VALID_SCOPES

DEMO_ACCOUNTS = [
    {
        "id": "user_demo_owner",
        "username": "demo_owner",
        "display_name": "Lakshmi & Demo Stores Owner",
        "password": "MelonwaveDemo!2026",
        "role": "merchant_user",
    },
    {
        "id": "user_demo_isolated",
        "username": "demo_isolated",
        "display_name": "Kaveri Groceries Owner",
        "password": "IsolatedDemo!2026",
        "role": "merchant_user",
    },
]

CONSENT_NOTICES = [
    {
        "id": "notice_v1_en",
        "version": "1.0",
        "language": "en",
        "title": "Business Twin AI — DPDP Privacy & Consent Notice (v1.0)",
        "body_markdown": (
            "Independent hackathon prototype using synthetic demo records only. "
            "You control each optional processing purpose separately (`sales_forecast`, `expense_analysis`, "
            "`inventory_analysis`, `debt_simulation`, and one-time `partner_share`). "
            "All optional permissions start OFF. You may grant, inspect, export, correct, withdraw consent, "
            "or delete your profile/data at any time. Withdrawing consent immediately stops new runs and invalidates derived forecasts/scenarios. "
            "No real bank credentials, UPI PINs, PAN, Aadhaar, contacts, or live loan applications are collected."
        ),
        "retention_summary": "Demo user records: 30 days configurable retention; minimal pseudonymous security/audit logs: 90 days.",
        "grievance_contact": "Local Prototype Grievance Officer (in-app Privacy Centre ticket queue)",
    },
    {
        "id": "notice_v1_hi",
        "version": "1.0",
        "language": "hi",
        "title": "बिज़नेस ट्विन AI — DPDP गोपनीयता और सहमति सूचना (v1.0)",
        "body_markdown": (
            "यह केवल सिंथेटिक डेमो डेटा का उपयोग करने वाला एक स्वतंत्र हैकथॉन प्रोटोटाइप है। "
            "आप प्रत्येक वैकल्पिक उद्देश्य (`sales_forecast`, `expense_analysis`, `inventory_analysis`, `debt_simulation`, और `partner_share`) "
            "के लिए अलग से सहमति दे या वापस ले सकते हैं। सभी वैकल्पिक अनुमतियाँ शुरू में बंद (OFF) रहती हैं। "
            "सहमति वापस लेने पर नए और कैश्ड पूर्वानुमान तुरंत अमान्य हो जाते हैं। कोई वास्तविक बैंक, पैन, आधार या यूपीआई पिन नहीं लिया जाता।"
        ),
        "retention_summary": "डेमो रिकॉर्ड: 30 दिन; न्यूनतम सुरक्षा ऑडिट लॉग: 90 दिन।",
        "grievance_contact": "स्थानीय प्रोटोटाइप शिकायत अधिकारी (ऐप में Privacy Centre टिकट)",
    },
    {
        "id": "notice_v1_kn",
        "version": "1.0",
        "language": "kn",
        "title": "ಬಿಸಿನೆಸ್ ಟ್ವಿನ್ AI — DPDP ಗೌಪ್ಯತೆ ಮತ್ತು ಸಮ್ಮತಿ ಸೂಚನೆ (v1.0)",
        "body_markdown": (
            "ಇದು ಸಿಂಥೆಟಿಕ್ ಡೆಮೊ ಡೇಟಾವನ್ನು ಮಾತ್ರ ಬಳಸುವ ಸ್ವತಂತ್ರ ಹ್ಯಾಕಥಾನ್ ಮಾದರಿಯಾಗಿದೆ. "
            "ಪ್ರತಿಯೊಂದು ಐಚ್ಛಿಕ ಉದ್ದೇಶಕ್ಕೂ (`sales_forecast`, `expense_analysis`, `inventory_analysis`, `debt_simulation`, `partner_share`) "
            "ನೀವು ಪ್ರತ್ಯೇಕವಾಗಿ ಸಮ್ಮತಿ ನೀಡಬಹುದು ಅಥವಾ ಹಿಂಪಡೆಯಬಹುದು. ಎಲ್ಲಾ ಐಚ್ಛಿಕ ಅನುಮತಿಗಳು ಪ್ರಾರಂಭದಲ್ಲಿ OFF ಆಗಿರುತ್ತವೆ. "
            "ಸಮ್ಮತಿ ಹಿಂಪಡೆದ ತಕ್ಷಣ ಹೊಸ ಮತ್ತು ಸಂಗ್ರಹಿತ ಮುನ್ಸೂಚನೆಗಳು ನಿಷ್ಕ್ರಿಯಗೊಳ್ಳುತ್ತವೆ. ನಿಜವಾದ ಬ್ಯಾಂಕ್, ಪ್ಯಾನ್, ಆಧಾರ್ ಅಥವಾ UPI ಪಿನ್ ಸಂಗ್ರಹಿಸಲಾಗುವುದಿಲ್ಲ."
        ),
        "retention_summary": "ಡೆಮೊ ದಾಖಲೆಗಳು: 30 ದಿನಗಳು; ಕನಿಷ್ಠ ಭದ್ರತಾ ಆಡಿಟ್ ಲಾಗ್‌ಗಳು: 90 ದಿನಗಳು.",
        "grievance_contact": "ಸ್ಥಳೀಯ ದೂರು ಅಧಿಕಾರಿ (Privacy Centre ಟಿಕೆಟ್ ವ್ಯವಸ್ಥೆ)",
    },
]


def write_sample_csv_templates() -> None:
    """Create clean synthetic CSV templates and data dictionary in backend/data/sample/."""
    sample_dir = BACKEND_DIR / "data" / "sample"
    sample_dir.mkdir(parents=True, exist_ok=True)

    (sample_dir / "sales_template.csv").write_text(
        "\n".join(
            [
                "sale_date,sku_code,channel,units_sold,unit_price_inr,unit_cost_inr,stockout_units,is_closed_day",
                "2026-12-16,KIR-RICE25,upi,3,1350.00,1120.00,0,0",
                "2026-12-16,KIR-OIL1L,cash,9,145.00,122.00,0,0",
                "2026-12-16,KIR-DAL1K,upi,7,168.00,136.00,1,0",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    (sample_dir / "expenses_template.csv").write_text(
        "\n".join(
            [
                "expense_date,category,amount_inr,is_fixed,is_capex,note",
                "2026-12-16,supplies,850.00,0,0,Packaging bags and delivery cartage",
                "2026-12-16,maintenance,1200.00,0,0,Weighing scale calibration",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    (sample_dir / "inventory_template.csv").write_text(
        "\n".join(
            [
                "event_date,sku_code,event_type,quantity_delta,unit_cost_inr,note",
                "2026-12-16,KIR-RICE25,restock,15,1120.00,Wholesale market restock",
                "2026-12-16,KIR-OIL1L,restock,30,122.00,Distributor delivery",
            ]
        )
        + "\n",
        encoding="utf-8",
    )


def seed_database(reset: bool = False) -> dict[str, int]:
    """Seed users, notices, 60 synthetic merchants, and default OFF consents."""
    settings = get_settings()
    apply_migrations()
    write_sample_csv_templates()

    with SessionLocal() as db:
        if reset:
            for model in (
                MockHandoff,
                RightsRequest,
                JobRun,
                ScenarioRecord,
                ForecastRecord,
                ImportBatch,
                DailyCashSnapshot,
                LoanRepayment,
                Loan,
                Purchase,
                Expense,
                DailySale,
                InventoryLot,
                Product,
                EffectiveConsent,
                ConsentEvent,
                MerchantMembership,
                Merchant,
                UserSession,
                AuditEvent,
                ConsentNotice,
                User,
            ):
                db.execute(delete(model))
            db.commit()

        existing_merchant = db.scalar(select(Merchant.id).limit(1))
        if existing_merchant is not None and not reset:
            return {"already_seeded": 1}

        now_iso = datetime.now(timezone.utc).isoformat()
        for acc in DEMO_ACCOUNTS:
            db.add(
                User(
                    id=acc["id"],
                    username=acc["username"],
                    display_name=acc["display_name"],
                    password_hash=hash_password(acc["password"]),
                    role=acc["role"],
                    is_active=1,
                    created_at=now_iso,
                )
            )
        db.flush()

        for notice in CONSENT_NOTICES:
            db.add(
                ConsentNotice(
                    id=notice["id"],
                    version=notice["version"],
                    language=notice["language"],
                    title=notice["title"],
                    body_markdown=notice["body_markdown"],
                    categories_json=json.dumps(
                        ["aggregated_daily_sales", "operating_expenses", "sku_inventory", "loan_terms"]
                    ),
                    purposes_json=json.dumps(SCOPE_PURPOSES),
                    retention_summary=notice["retention_summary"],
                    grievance_contact=notice["grievance_contact"],
                    published_at=now_iso,
                )
            )

        dataset = generate_synthetic_dataset(
            seed=settings.demo_seed,
            as_of_date=settings.demo_as_of_date,
            total_merchants=60,
            days=400,
        )

        for m in dataset.merchants:
            owner_key = m.pop("owner")
            enc_notes = encrypt_payload(
                f"Synthetic demo profile for {m['name']} ({m['city']}).",
                aad_context=f"{m['id']}:merchants:notes",
            )
            db.add(Merchant(**m, encrypted_notes=enc_notes))
            db.flush()

            if owner_key == "demo_owner":
                user_id = "user_demo_owner"
            elif owner_key == "demo_isolated":
                user_id = "user_demo_isolated"
            else:
                user_id = None

            if user_id:
                db.add(
                    MerchantMembership(
                        id=str(uuid.uuid4()),
                        user_id=user_id,
                        merchant_id=m["id"],
                        role="owner",
                        created_at=now_iso,
                    )
                )
                # All optional scopes start OFF (granted=0) per Section 0A
                for scope in VALID_SCOPES:
                    db.add(
                        EffectiveConsent(
                            id=str(uuid.uuid4()),
                            user_id=user_id,
                            merchant_id=m["id"],
                            scope=scope,
                            purpose=SCOPE_PURPOSES[scope],
                            notice_version="1.0",
                            granted=0,
                            recipient=None,
                            expires_at=None,
                            consent_version=1,
                            updated_at=now_iso,
                        )
                    )

        db.commit()

        # Bulk insert domain tables efficiently
        db.bulk_insert_mappings(Product, dataset.products)
        db.bulk_insert_mappings(InventoryLot, dataset.inventory_lots)
        db.bulk_insert_mappings(DailySale, dataset.daily_sales)
        db.bulk_insert_mappings(Expense, dataset.expenses)
        db.bulk_insert_mappings(Purchase, dataset.purchases)
        db.bulk_insert_mappings(Loan, dataset.loans)
        db.bulk_insert_mappings(LoanRepayment, dataset.loan_repayments)
        db.bulk_insert_mappings(DailyCashSnapshot, dataset.snapshots)
        db.commit()

        return {
            "merchants": len(dataset.merchants),
            "products": len(dataset.products),
            "daily_sales": len(dataset.daily_sales),
            "snapshots": len(dataset.snapshots),
        }


if __name__ == "__main__":
    import sys

    do_reset = "--reset" in sys.argv
    stats = seed_database(reset=do_reset)
    print(f"Seed result: {stats}")
