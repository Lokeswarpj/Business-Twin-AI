"""Inventory management, manual ledger entries, and secure CSV import preview/commit routes."""

from __future__ import annotations

import csv
import hashlib
import io
import math
import re
import secrets
import uuid
from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import BACKEND_DIR
from app.db import get_db
from app.finance.accounting import recompute_merchant_snapshots
from app.models import (
    DailySale,
    Expense,
    ImportBatch,
    InventoryLot,
    Product,
    User,
    UserSession,
)
from app.schemas import ImportCommitRequest, InventoryEventRequest, ManualTransactionRequest
from app.services.audit import record_audit_event
from app.services.auth import enforce_rate_limit, get_current_session_and_user, require_csrf
from app.services.policy import check_access, invalidate_merchant_forecasts

router = APIRouter(tags=["inventory_and_import"])

MAX_CSV_BYTES = 2 * 1024 * 1024  # 2 MB limit
PROHIBITED_PII_HEADERS = {
    "pan",
    "aadhaar",
    "aadhar",
    "upi_pin",
    "upi_id",
    "vpa",
    "phone",
    "mobile",
    "account_number",
    "bank_account",
    "ifsc",
    "customer_name",
    "customer_phone",
    "email",
}
PII_VALUE_RE = re.compile(r"(?:\b[A-Z]{5}\d{4}[A-Z]\b|\b\d{12}\b)")

REQUIRED_HEADERS = {
    "sales": [
        "sale_date",
        "sku_code",
        "channel",
        "units_sold",
        "unit_price_inr",
        "unit_cost_inr",
        "stockout_units",
        "is_closed_day",
    ],
    "expenses": ["expense_date", "category", "amount_inr", "is_fixed", "is_capex", "note"],
    "inventory": ["event_date", "sku_code", "event_type", "quantity_delta", "unit_cost_inr", "note"],
}

# Ephemeral preview cache (only parsed validated rows, never raw CSV file bytes)
_IMPORT_PREVIEW_CACHE: dict[str, dict[str, object]] = {}


def _parse_finite_nonneg_float(raw: str, field_name: str, max_val: float = 10_000_000.0) -> float:
    val = float(raw)
    if not math.isfinite(val) or val < 0 or val > max_val:
        raise ValueError(f"{field_name} must be finite and between 0 and {max_val:,.0f}.")
    return val


def _validate_iso_date(raw: str, field_name: str) -> str:
    try:
        date.fromisoformat(raw.strip())
    except ValueError as exc:
        raise ValueError(f"{field_name} must be YYYY-MM-DD.") from exc
    return raw.strip()


@router.get("/api/templates/{kind}")
def download_csv_template(kind: str) -> Response:
    """Download synthetic CSV template (sales, expenses, or inventory)."""
    if kind not in REQUIRED_HEADERS:
        raise HTTPException(status_code=404, detail="Unknown template kind.")
    path = BACKEND_DIR / "data" / "sample" / f"{kind}_template.csv"
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Sample template file missing.")
    return Response(
        content=path.read_text(encoding="utf-8"),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{kind}_template.csv"'},
    )


@router.get("/api/merchants/{merchant_id}/inventory")
def get_merchant_inventory(
    merchant_id: str,
    session_and_user: tuple[UserSession, User] = Depends(get_current_session_and_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """List SKU stock levels, recent sell-through, cash tied up, and reorder suggestions."""
    _, user = session_and_user
    check_access(
        db,
        user=user,
        merchant_id=merchant_id,
        required_scopes=["inventory_analysis"],
        purpose="Inspect SKU inventory levels and reorder guidance",
        resource="inventory:read",
    )
    products = db.scalars(
        select(Product).where(Product.merchant_id == merchant_id).order_by(Product.sku_code.asc())
    ).all()
    if not products:
        return {
            "merchant_id": merchant_id,
            "has_sku_data": False,
            "total_cash_tied_up_inr": 0.0,
            "items": [],
            "note": "No SKU records found for this merchant. Add SKUs or import inventory CSV.",
        }

    recent_sales = db.scalars(
        select(DailySale).where(DailySale.merchant_id == merchant_id)
    ).all()
    units_by_prod: dict[str, list[int]] = {}
    stockouts_by_prod: dict[str, int] = {}
    dates_set = sorted({s.sale_date for s in recent_sales})
    recent_cutoff = dates_set[-30] if len(dates_set) >= 30 else (dates_set[0] if dates_set else "2000-01-01")
    obs_days = max(1, min(30, len(dates_set)))

    for s in recent_sales:
        if s.product_id and s.sale_date >= recent_cutoff:
            units_by_prod.setdefault(s.product_id, []).append(s.units_sold)
            stockouts_by_prod[s.product_id] = stockouts_by_prod.get(s.product_id, 0) + s.stockout_units

    items = []
    total_tied_paise = 0
    for pr in products:
        sold_30 = sum(units_by_prod.get(pr.id, []))
        avg_daily = sold_30 / obs_days
        days_of_cover = round(pr.current_stock_units / avg_daily, 1) if avg_daily > 0.05 else None
        tied_p = pr.current_stock_units * pr.unit_cost_paise
        total_tied_paise += tied_p
        target_stock = int(math.ceil(avg_daily * (pr.lead_time_days + 7))) + pr.safety_stock_units
        suggested_reorder = max(0, target_stock - pr.current_stock_units) if pr.current_stock_units <= pr.reorder_point_units else 0

        items.append(
            {
                "id": pr.id,
                "sku_code": pr.sku_code,
                "name": pr.name,
                "category": pr.category,
                "unit_price_inr": round(pr.unit_price_paise / 100.0, 2),
                "unit_cost_inr": round(pr.unit_cost_paise / 100.0, 2),
                "current_stock_units": pr.current_stock_units,
                "reorder_point_units": pr.reorder_point_units,
                "safety_stock_units": pr.safety_stock_units,
                "lead_time_days": pr.lead_time_days,
                "avg_daily_units_30d": round(avg_daily, 2),
                "recent_stockout_units_30d": stockouts_by_prod.get(pr.id, 0),
                "days_of_cover": days_of_cover,
                "cash_tied_up_inr": round(tied_p / 100.0, 2),
                "needs_reorder": pr.current_stock_units <= pr.reorder_point_units,
                "suggested_reorder_units": suggested_reorder,
                "estimated_reorder_cost_inr": round((suggested_reorder * pr.unit_cost_paise) / 100.0, 2),
            }
        )

    return {
        "merchant_id": merchant_id,
        "has_sku_data": True,
        "total_cash_tied_up_inr": round(total_tied_paise / 100.0, 2),
        "items": items,
        "note": "Observed stock counts are separated from simulated demand; reorder quantities include lead-time and safety buffer.",
    }


@router.post("/api/merchants/{merchant_id}/inventory/events")
def record_inventory_event(
    merchant_id: str,
    payload: InventoryEventRequest,
    session_and_user: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Record manual restock, writeoff, or adjustment without allowing negative stock."""
    _, user = session_and_user
    check_access(
        db,
        user=user,
        merchant_id=merchant_id,
        required_scopes=["inventory_analysis"],
        purpose="Record manual inventory stock movement",
        resource="inventory:event",
    )
    _validate_iso_date(payload.event_date, "event_date")
    prod = db.scalar(
        select(Product).where(Product.merchant_id == merchant_id, Product.sku_code == payload.sku_code)
    )
    if prod is None:
        raise HTTPException(status_code=404, detail=f"SKU '{payload.sku_code}' not found.")

    delta = payload.quantity_delta
    if payload.event_type == "writeoff" and delta > 0:
        delta = -delta
    new_stock = prod.current_stock_units + delta
    if new_stock < 0:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot reduce stock below zero (current={prod.current_stock_units}, delta={delta}).",
        )

    unit_cost_p = (
        int(round(payload.unit_cost_inr * 100))
        if payload.unit_cost_inr is not None
        else prod.unit_cost_paise
    )
    prod.current_stock_units = new_stock
    prod.unit_cost_paise = unit_cost_p
    now_iso = datetime.now(timezone.utc).isoformat()
    db.add(
        InventoryLot(
            id=str(uuid.uuid4()),
            merchant_id=merchant_id,
            product_id=prod.id,
            event_date=payload.event_date,
            event_type=payload.event_type,
            quantity_delta=delta,
            unit_cost_paise=unit_cost_p,
            provenance="manual",
            note=payload.note.strip() or None,
            created_at=now_iso,
        )
    )
    invalidate_merchant_forecasts(db, merchant_id, now_iso)
    recompute_merchant_snapshots(db, merchant_id)
    record_audit_event(
        db,
        actor_user_id=user.id,
        merchant_id=merchant_id,
        event_type="inventory_event_recorded",
        outcome="allowed",
        resource="inventory:event",
        details={"sku_code": prod.sku_code, "event_type": payload.event_type},
        commit=True,
    )
    return {
        "ok": True,
        "sku_code": prod.sku_code,
        "new_stock_units": prod.current_stock_units,
    }


@router.post("/api/merchants/{merchant_id}/transactions")
def record_manual_transaction(
    merchant_id: str,
    payload: ManualTransactionRequest,
    session_and_user: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Record manual synthetic sale, expense, or opening cash adjustment and recompute twin."""
    _, user = session_and_user
    req_scopes = ["sales_forecast"] if payload.entry_type == "sale" else ["expense_analysis"]
    merchant = check_access(
        db,
        user=user,
        merchant_id=merchant_id,
        required_scopes=req_scopes,
        purpose="Record manual business transaction",
        resource="transactions:create",
    )
    _validate_iso_date(payload.entry_date, "entry_date")
    now_iso = datetime.now(timezone.utc).isoformat()
    amt_paise = int(round(payload.amount_inr * 100))

    if payload.entry_type == "sale":
        prod = None
        if payload.sku_code:
            prod = db.scalar(
                select(Product).where(
                    Product.merchant_id == merchant_id, Product.sku_code == payload.sku_code
                )
            )
        units = max(1, payload.units)
        unit_price_p = int(round(amt_paise / units))
        unit_cost_p = prod.unit_cost_paise if prod else int(round(unit_price_p * 0.72))
        if prod:
            if prod.current_stock_units < units:
                raise HTTPException(
                    status_code=400,
                    detail=f"Insufficient stock for {prod.sku_code}: available={prod.current_stock_units}.",
                )
            prod.current_stock_units -= units

        db.add(
            DailySale(
                id=str(uuid.uuid4()),
                merchant_id=merchant_id,
                product_id=prod.id if prod else None,
                sale_date=payload.entry_date,
                channel=payload.channel,
                units_sold=units,
                unit_price_paise=unit_price_p,
                unit_cost_paise=unit_cost_p,
                revenue_paise=units * unit_price_p,
                cogs_paise=units * unit_cost_p,
                stockout_units=0,
                is_closed_day=0,
                provenance="manual",
                import_batch_id=None,
                created_at=now_iso,
            )
        )
    elif payload.entry_type == "expense":
        db.add(
            Expense(
                id=str(uuid.uuid4()),
                merchant_id=merchant_id,
                expense_date=payload.entry_date,
                category=payload.category.strip() or "other",
                amount_paise=amt_paise,
                is_fixed=1 if payload.is_fixed else 0,
                is_capex=1 if payload.is_capex else 0,
                provenance="manual",
                import_batch_id=None,
                note=payload.note.strip() or None,
                created_at=now_iso,
            )
        )
    else:
        merchant.opening_cash_paise = amt_paise
        merchant.updated_at = now_iso

    invalidate_merchant_forecasts(db, merchant_id, now_iso)
    recomputed = recompute_merchant_snapshots(db, merchant_id)
    record_audit_event(
        db,
        actor_user_id=user.id,
        merchant_id=merchant_id,
        event_type="manual_transaction_recorded",
        outcome="allowed",
        resource="transactions:create",
        details={"entry_type": payload.entry_type, "recomputed_snapshots": recomputed},
        commit=True,
    )
    return {"ok": True, "entry_type": payload.entry_type, "recomputed_snapshots": recomputed}


@router.post("/api/merchants/{merchant_id}/import/preview")
async def preview_csv_import(
    merchant_id: str,
    import_kind: str = Form(...),
    file: UploadFile = File(...),
    session_and_user: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Validate synthetic CSV schema, size, PII rejection, and return preview token (raw file discarded)."""
    _, user = session_and_user
    enforce_rate_limit("csv_import", user.id, limit=20, window_seconds=60)
    if import_kind not in REQUIRED_HEADERS:
        raise HTTPException(status_code=400, detail="import_kind must be sales, expenses, or inventory.")

    scope_map = {
        "sales": ["sales_forecast"],
        "expenses": ["expense_analysis"],
        "inventory": ["inventory_analysis"],
    }
    check_access(
        db,
        user=user,
        merchant_id=merchant_id,
        required_scopes=scope_map[import_kind],
        purpose=f"Preview synthetic {import_kind} CSV import",
        resource="import:preview",
    )

    raw_bytes = await file.read()
    if len(raw_bytes) == 0:
        raise HTTPException(status_code=400, detail="Uploaded CSV file is empty.")
    if len(raw_bytes) > MAX_CSV_BYTES:
        raise HTTPException(status_code=413, detail="CSV exceeds maximum allowed size of 2 MB.")

    file_sha256 = hashlib.sha256(raw_bytes).hexdigest()
    dup = db.scalar(
        select(ImportBatch).where(
            ImportBatch.merchant_id == merchant_id,
            ImportBatch.import_kind == import_kind,
            ImportBatch.file_sha256 == file_sha256,
        )
    )
    if dup is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Duplicate CSV import detected (identical file already committed for this merchant).",
        )

    try:
        text_content = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise HTTPException(status_code=400, detail="CSV must be valid UTF-8 text.") from exc
    finally:
        # Explicitly drop raw_bytes reference after decoding
        del raw_bytes

    reader = csv.DictReader(io.StringIO(text_content))
    if not reader.fieldnames:
        raise HTTPException(status_code=400, detail="CSV header row is missing.")

    headers_norm = [h.strip().lower() for h in reader.fieldnames]
    for h in headers_norm:
        if any(pii in h for pii in PROHIBITED_PII_HEADERS):
            record_audit_event(
                db,
                actor_user_id=user.id,
                merchant_id=merchant_id,
                event_type="csv_pii_rejected",
                outcome="denied",
                resource="import:preview",
                details={"reason": "prohibited_identifier_column"},
                commit=True,
            )
            raise HTTPException(
                status_code=400,
                detail=f"Prohibited personal/banking identifier column detected ('{h}'). Use synthetic aggregate templates only.",
            )

    expected = REQUIRED_HEADERS[import_kind]
    missing_cols = [c for c in expected if c not in headers_norm]
    if missing_cols:
        raise HTTPException(
            status_code=400,
            detail=f"Missing required columns for {import_kind}: {', '.join(missing_cols)}",
        )

    sku_rows = db.scalars(select(Product).where(Product.merchant_id == merchant_id)).all()
    sku_map = {p.sku_code: p for p in sku_rows}

    parsed_rows: list[dict] = []
    errors: list[dict] = []
    for row_num, raw_row in enumerate(reader, start=2):
        if row_num > 5002:
            errors.append({"row": row_num, "error": "Maximum 5,000 rows per upload exceeded."})
            break
        row = {k.strip().lower(): (v.strip() if v is not None else "") for k, v in raw_row.items() if k}
        # Scan values for accidental PAN / 12-digit Aadhaar patterns
        if any(PII_VALUE_RE.search(val) for val in row.values()):
            errors.append({"row": row_num, "error": "Prohibited PAN/Aadhaar-like identifier pattern detected."})
            continue
        try:
            if import_kind == "sales":
                dt = _validate_iso_date(row["sale_date"], "sale_date")
                ch = row["channel"].lower()
                if ch not in {"upi", "cash", "card"}:
                    raise ValueError("channel must be upi, cash, or card.")
                units = int(row["units_sold"])
                if units < 0 or units > 100_000:
                    raise ValueError("units_sold must be 0..100000.")
                price_inr = _parse_finite_nonneg_float(row["unit_price_inr"], "unit_price_inr")
                cost_inr = _parse_finite_nonneg_float(row["unit_cost_inr"], "unit_cost_inr")
                so_units = int(row["stockout_units"])
                if so_units < 0:
                    raise ValueError("stockout_units must be nonnegative.")
                closed = int(row["is_closed_day"])
                if closed not in (0, 1):
                    raise ValueError("is_closed_day must be 0 or 1.")
                sku_code = row["sku_code"]
                parsed_rows.append(
                    {
                        "sale_date": dt,
                        "sku_code": sku_code,
                        "product_id": sku_map[sku_code].id if sku_code in sku_map else None,
                        "channel": ch,
                        "units_sold": units,
                        "unit_price_paise": int(round(price_inr * 100)),
                        "unit_cost_paise": int(round(cost_inr * 100)),
                        "stockout_units": so_units,
                        "is_closed_day": closed,
                    }
                )
            elif import_kind == "expenses":
                dt = _validate_iso_date(row["expense_date"], "expense_date")
                cat = row["category"].lower()
                if not cat:
                    raise ValueError("category is required.")
                amt_inr = _parse_finite_nonneg_float(row["amount_inr"], "amount_inr")
                is_fixed = int(row["is_fixed"])
                is_capex = int(row["is_capex"])
                if is_fixed not in (0, 1) or is_capex not in (0, 1):
                    raise ValueError("is_fixed and is_capex must be 0 or 1.")
                parsed_rows.append(
                    {
                        "expense_date": dt,
                        "category": cat,
                        "amount_paise": int(round(amt_inr * 100)),
                        "is_fixed": is_fixed,
                        "is_capex": is_capex,
                        "note": row["note"][:160],
                    }
                )
            else:
                dt = _validate_iso_date(row["event_date"], "event_date")
                sku_code = row["sku_code"]
                if sku_code not in sku_map:
                    raise ValueError(f"Unknown sku_code '{sku_code}' for this merchant.")
                ev_type = row["event_type"].lower()
                if ev_type not in {"restock", "writeoff", "adjustment"}:
                    raise ValueError("event_type must be restock, writeoff, or adjustment.")
                qty = int(row["quantity_delta"])
                cost_inr = _parse_finite_nonneg_float(row["unit_cost_inr"], "unit_cost_inr")
                parsed_rows.append(
                    {
                        "event_date": dt,
                        "sku_code": sku_code,
                        "product_id": sku_map[sku_code].id,
                        "event_type": ev_type,
                        "quantity_delta": qty,
                        "unit_cost_paise": int(round(cost_inr * 100)),
                        "note": row["note"][:160],
                    }
                )
        except Exception as exc:
            errors.append({"row": row_num, "error": str(exc)})

    if errors:
        return {
            "valid": False,
            "import_kind": import_kind,
            "row_count": len(parsed_rows) + len(errors),
            "valid_row_count": len(parsed_rows),
            "errors": errors[:25],
            "preview_token": None,
        }

    if not parsed_rows:
        raise HTTPException(status_code=400, detail="CSV contained 0 data rows.")

    token = secrets.token_urlsafe(24)
    _IMPORT_PREVIEW_CACHE[token] = {
        "user_id": user.id,
        "merchant_id": merchant_id,
        "import_kind": import_kind,
        "file_sha256": file_sha256,
        "rows": parsed_rows,
    }
    return {
        "valid": True,
        "import_kind": import_kind,
        "row_count": len(parsed_rows),
        "valid_row_count": len(parsed_rows),
        "errors": [],
        "preview_token": token,
        "sample_rows": parsed_rows[:5],
        "notice": "Raw upload discarded after validation. Confirm commit to update ledger atomically.",
    }


@router.post("/api/merchants/{merchant_id}/import/commit")
def commit_csv_import(
    merchant_id: str,
    payload: ImportCommitRequest,
    session_and_user: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Atomically commit a validated CSV preview and recompute digital twin snapshots."""
    _, user = session_and_user
    scope_map = {
        "sales": ["sales_forecast"],
        "expenses": ["expense_analysis"],
        "inventory": ["inventory_analysis"],
    }
    check_access(
        db,
        user=user,
        merchant_id=merchant_id,
        required_scopes=scope_map[payload.import_kind],
        purpose=f"Commit validated {payload.import_kind} CSV import",
        resource="import:commit",
    )

    cached = _IMPORT_PREVIEW_CACHE.get(payload.preview_token)
    if (
        cached is None
        or cached["user_id"] != user.id
        or cached["merchant_id"] != merchant_id
        or cached["import_kind"] != payload.import_kind
    ):
        raise HTTPException(status_code=404, detail="Import preview expired or invalid.")

    file_sha256 = str(cached["file_sha256"])
    dup = db.scalar(
        select(ImportBatch).where(
            ImportBatch.merchant_id == merchant_id,
            ImportBatch.import_kind == payload.import_kind,
            ImportBatch.file_sha256 == file_sha256,
        )
    )
    if dup is not None:
        raise HTTPException(status_code=409, detail="Duplicate CSV import already committed.")

    rows: list[dict] = cached["rows"]  # type: ignore[assignment]
    batch_id = str(uuid.uuid4())
    now_iso = datetime.now(timezone.utc).isoformat()
    db.add(
        ImportBatch(
            id=batch_id,
            merchant_id=merchant_id,
            user_id=user.id,
            import_kind=payload.import_kind,
            file_sha256=file_sha256,
            row_count=len(rows),
            status="committed",
            created_at=now_iso,
        )
    )

    if payload.import_kind == "sales":
        for r in rows:
            rev_p = r["units_sold"] * r["unit_price_paise"]
            cogs_p = r["units_sold"] * r["unit_cost_paise"]
            db.add(
                DailySale(
                    id=str(uuid.uuid4()),
                    merchant_id=merchant_id,
                    product_id=r["product_id"],
                    sale_date=r["sale_date"],
                    channel=r["channel"],
                    units_sold=r["units_sold"],
                    unit_price_paise=r["unit_price_paise"],
                    unit_cost_paise=r["unit_cost_paise"],
                    revenue_paise=rev_p,
                    cogs_paise=cogs_p,
                    stockout_units=r["stockout_units"],
                    is_closed_day=r["is_closed_day"],
                    provenance="csv",
                    import_batch_id=batch_id,
                    created_at=now_iso,
                )
            )
            if r["product_id"]:
                prod = db.scalar(select(Product).where(Product.id == r["product_id"]))
                if prod:
                    prod.current_stock_units = max(0, prod.current_stock_units - r["units_sold"])
    elif payload.import_kind == "expenses":
        for r in rows:
            db.add(
                Expense(
                    id=str(uuid.uuid4()),
                    merchant_id=merchant_id,
                    expense_date=r["expense_date"],
                    category=r["category"],
                    amount_paise=r["amount_paise"],
                    is_fixed=r["is_fixed"],
                    is_capex=r["is_capex"],
                    provenance="csv",
                    import_batch_id=batch_id,
                    note=r["note"] or None,
                    created_at=now_iso,
                )
            )
    else:
        for r in rows:
            prod = db.scalar(select(Product).where(Product.id == r["product_id"]))
            if prod is None:
                raise HTTPException(status_code=400, detail="SKU missing during commit.")
            delta = -abs(r["quantity_delta"]) if r["event_type"] == "writeoff" else r["quantity_delta"]
            if prod.current_stock_units + delta < 0:
                raise HTTPException(
                    status_code=400,
                    detail=f"Stock for {prod.sku_code} cannot go negative.",
                )
            prod.current_stock_units += delta
            prod.unit_cost_paise = r["unit_cost_paise"]
            db.add(
                InventoryLot(
                    id=str(uuid.uuid4()),
                    merchant_id=merchant_id,
                    product_id=prod.id,
                    event_date=r["event_date"],
                    event_type=r["event_type"],
                    quantity_delta=delta,
                    unit_cost_paise=r["unit_cost_paise"],
                    provenance="csv",
                    note=r["note"] or None,
                    created_at=now_iso,
                )
            )

    _IMPORT_PREVIEW_CACHE.pop(payload.preview_token, None)
    invalidate_merchant_forecasts(db, merchant_id, now_iso)
    db.commit()
    recomputed = recompute_merchant_snapshots(db, merchant_id)

    record_audit_event(
        db,
        actor_user_id=user.id,
        merchant_id=merchant_id,
        event_type="csv_import_committed",
        outcome="allowed",
        resource="import:commit",
        details={"import_kind": payload.import_kind, "row_count": len(rows)},
        commit=True,
    )
    return {
        "ok": True,
        "batch_id": batch_id,
        "rows_committed": len(rows),
        "recomputed_snapshots": recomputed,
    }
