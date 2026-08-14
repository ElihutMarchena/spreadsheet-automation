"""Investor KPIs from raw extract tables (pandas, no SQL)."""
from __future__ import annotations

import math
from typing import Any

import pandas as pd


def _finite_or_none(value: Any) -> Any:
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        if not math.isfinite(float(value)):
            return None
    return value


def _sheet_safe(value: Any) -> Any:
    cleaned = _finite_or_none(value)
    return "" if cleaned is None else cleaned

CENTS_FIELDS = {
    "subtotal": ("subtotal_cents", "base_price_cents", "price_cents"),
    "service_fee": ("service_fee_cents",),
    "change_order": ("price_cents", "total_paid_cents"),
}
DATE_FIELDS = ("created_at", "paid_at", "completed_at", "updated_at", "inserted_at")
USER_ID_FIELDS = ("user_id", "homeowner_id", "customer_id", "owner_id")
CONTRACTOR_ID_FIELDS = ("contractor_id", "pro_id")


def _first_present(df: pd.DataFrame, candidates: tuple[str, ...]) -> str | None:
    for name in candidates:
        if name in df.columns:
            return name
    return None


def _to_frame(rows: list[dict[str, Any]]) -> pd.DataFrame:
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(rows)


def _coalesce_cents(df: pd.DataFrame, candidates: tuple[str, ...]) -> pd.Series:
    if df.empty:
        return pd.Series(dtype="int64")
    series = pd.Series(0, index=df.index, dtype="int64")
    remaining = pd.Series(True, index=df.index)
    for field in candidates:
        if field not in df.columns:
            continue
        values = pd.to_numeric(df[field], errors="coerce")
        use = remaining & values.notna()
        series = series.where(~use, values.fillna(0).astype("int64"))
        remaining = remaining & ~use
    return series


def _parse_dates(df: pd.DataFrame) -> pd.Series:
    if df.empty:
        return pd.Series(dtype="datetime64[ns, UTC]")
    col = _first_present(df, DATE_FIELDS)
    if not col:
        return pd.Series(pd.NaT, index=df.index)
    return pd.to_datetime(df[col], errors="coerce", utc=True)


def _receipt_source(data: dict[str, list[dict[str, Any]]]) -> pd.DataFrame:
    receipts = _to_frame(data.get("ticket_receipts") or [])
    if not receipts.empty:
        return receipts
    return _to_frame(data.get("tickets") or [])


def _paid_change_orders(data: dict[str, list[dict[str, Any]]]) -> pd.DataFrame:
    cos = _to_frame(data.get("change_orders") or [])
    if cos.empty:
        return cos
    if "payment_status" not in cos.columns:
        return cos.iloc[0:0].copy()
    mask = cos["payment_status"].astype(str).str.lower().eq("paid")
    return cos.loc[mask].copy()


def core_metrics(data: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    tickets = _to_frame(data.get("tickets") or [])
    receipts = _to_frame(data.get("ticket_receipts") or [])
    users = _to_frame(data.get("users") or [])
    contractors = _to_frame(data.get("contractors") or [])
    change_orders = _to_frame(data.get("change_orders") or [])
    source = _receipt_source(data)
    paid_cos = _paid_change_orders(data)

    ticket_subtotal_cents = int(_coalesce_cents(source, CENTS_FIELDS["subtotal"]).sum())
    ticket_service_fee_cents = int(_coalesce_cents(source, CENTS_FIELDS["service_fee"]).sum())
    paid_change_orders_cents = int(_coalesce_cents(paid_cos, CENTS_FIELDS["change_order"]).sum())
    gmv_cents = ticket_subtotal_cents + paid_change_orders_cents
    net_revenue_cents = ticket_service_fee_cents

    take_rate_pct: float | None = None
    if ticket_subtotal_cents > 0 and ticket_service_fee_cents > 0:
        take_rate_pct = round((ticket_service_fee_cents / ticket_subtotal_cents) * 100, 2)

    return {
        "users_total": int(len(users)),
        "contractors_total": int(len(contractors)),
        "tickets_total": int(len(tickets)),
        "ticket_receipts_total": int(len(receipts)),
        "change_orders_total": int(len(change_orders)),
        "ticket_subtotal_cents": ticket_subtotal_cents,
        "ticket_service_fee_cents": ticket_service_fee_cents,
        "paid_change_orders_cents": paid_change_orders_cents,
        "gmv_cents": gmv_cents,
        "gmv_dollars": round(gmv_cents / 100, 2),
        "net_revenue_cents": net_revenue_cents,
        "net_revenue_dollars": round(net_revenue_cents / 100, 2),
        "take_rate_pct": take_rate_pct,
    }


def _period_frame(data: dict[str, list[dict[str, Any]]]) -> pd.DataFrame:
    source = _receipt_source(data).copy()
    paid_cos = _paid_change_orders(data).copy()

    frames: list[pd.DataFrame] = []
    if not source.empty:
        part = pd.DataFrame(
            {
                "event_at": _parse_dates(source),
                "gmv_cents": _coalesce_cents(source, CENTS_FIELDS["subtotal"]),
                "net_revenue_cents": _coalesce_cents(source, CENTS_FIELDS["service_fee"]),
            }
        )
        frames.append(part)
    if not paid_cos.empty:
        part = pd.DataFrame(
            {
                "event_at": _parse_dates(paid_cos),
                "gmv_cents": _coalesce_cents(paid_cos, CENTS_FIELDS["change_order"]),
                "net_revenue_cents": 0,
            }
        )
        frames.append(part)

    if not frames:
        return pd.DataFrame(columns=["event_at", "gmv_cents", "net_revenue_cents"])
    out = pd.concat(frames, ignore_index=True)
    out["event_at"] = pd.to_datetime(out["event_at"], utc=True, errors="coerce")
    return out.dropna(subset=["event_at"])


def _rollup(period_df: pd.DataFrame, freq: str, label: str) -> list[dict[str, Any]]:
    if period_df.empty:
        return []
    work = period_df.copy()
    work["event_at"] = pd.to_datetime(work["event_at"], utc=True, errors="coerce")
    work = work.dropna(subset=["event_at"])
    if work.empty:
        return []
    work = work.set_index(pd.DatetimeIndex(work["event_at"], name="event_at"))
    work = work.drop(columns=["event_at"]).sort_index()
    grouped = (
        work.resample(freq)
        .agg({"gmv_cents": "sum", "net_revenue_cents": "sum"})
        .reset_index()
    )
    grouped["gmv_dollars"] = (grouped["gmv_cents"] / 100).round(2)
    grouped["net_revenue_dollars"] = (grouped["net_revenue_cents"] / 100).round(2)
    pct = grouped["gmv_cents"].pct_change() * 100
    pct = pct.replace([float("inf"), float("-inf")], float("nan"))
    grouped["gmv_growth_pct"] = pct.round(2)
    grouped["period"] = grouped["event_at"].dt.strftime("%Y-%m-%d")
    grouped["window"] = label
    cols = [
        "window",
        "period",
        "gmv_cents",
        "gmv_dollars",
        "net_revenue_cents",
        "net_revenue_dollars",
        "gmv_growth_pct",
    ]
    records = grouped[cols].to_dict(orient="records")
    cleaned: list[dict[str, Any]] = []
    for record in records:
        item: dict[str, Any] = {}
        for key, value in record.items():
            item[key] = _finite_or_none(value)
        cleaned.append(item)
    return cleaned


def growth_metrics(data: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    period_df = _period_frame(data)
    weekly = _rollup(period_df, "W-MON", "weekly")
    monthly = _rollup(period_df, "MS", "monthly")

    def _latest_growth(rows: list[dict[str, Any]]) -> float | None:
        for row in reversed(rows):
            value = row.get("gmv_growth_pct")
            if value is not None and not (isinstance(value, float) and pd.isna(value)):
                return float(value)
        return None

    return {
        "weekly": weekly,
        "monthly": monthly,
        "latest_weekly_gmv_growth_pct": _latest_growth(weekly),
        "latest_monthly_gmv_growth_pct": _latest_growth(monthly),
    }


def user_contractor_metrics(data: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    tickets = _to_frame(data.get("tickets") or [])
    users = _to_frame(data.get("users") or [])
    contractors = _to_frame(data.get("contractors") or [])
    source = _receipt_source(data)

    tickets_total = len(tickets)

    projects_per_user: float | None = None
    if len(users):
        projects_per_user = round(tickets_total / len(users), 2)

    tickets_per_contractor: float | None = None
    if len(contractors):
        tickets_per_contractor = round(tickets_total / len(contractors), 2)

    avg_ticket_spend_cents: float | None = None
    avg_spend_per_user_cents: float | None = None
    if not source.empty:
        spend = _coalesce_cents(source, CENTS_FIELDS["subtotal"])
        if len(spend):
            avg_ticket_spend_cents = round(float(spend.mean()), 2)
        if len(users):
            avg_spend_per_user_cents = round(float(spend.sum()) / len(users), 2)

    user_col = _first_present(tickets, USER_ID_FIELDS) if not tickets.empty else None
    contractor_col = (
        _first_present(tickets, CONTRACTOR_ID_FIELDS) if not tickets.empty else None
    )
    active_users = int(tickets[user_col].nunique()) if user_col else None
    active_contractors = int(tickets[contractor_col].nunique()) if contractor_col else None

    return {
        "users_total": int(len(users)),
        "contractors_total": int(len(contractors)),
        "tickets_total": tickets_total,
        "projects_per_user": projects_per_user,
        "tickets_per_contractor": tickets_per_contractor,
        "avg_ticket_spend_cents": avg_ticket_spend_cents,
        "avg_ticket_spend_dollars": (
            round(avg_ticket_spend_cents / 100, 2) if avg_ticket_spend_cents is not None else None
        ),
        "avg_spend_per_user_cents": avg_spend_per_user_cents,
        "avg_spend_per_user_dollars": (
            round(avg_spend_per_user_cents / 100, 2)
            if avg_spend_per_user_cents is not None
            else None
        ),
        "active_users_with_tickets": active_users,
        "active_contractors_with_tickets": active_contractors,
    }


def summary_metrics(data: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    return {
        "core": core_metrics(data),
        "growth": growth_metrics(data),
        "users": user_contractor_metrics(data),
    }


def summary_rows_for_sheet(data: dict[str, list[dict[str, Any]]]) -> list[list[Any]]:
    """Flat metric/value rows for a Google Sheet summary tab."""
    core = core_metrics(data)
    users = user_contractor_metrics(data)
    growth = growth_metrics(data)
    rows: list[list[Any]] = [["metric", "value"]]
    for key, value in {**core, **users}.items():
        rows.append([key, _sheet_safe(value)])
    rows.append(["latest_weekly_gmv_growth_pct", _sheet_safe(growth["latest_weekly_gmv_growth_pct"])])
    rows.append(["latest_monthly_gmv_growth_pct", _sheet_safe(growth["latest_monthly_gmv_growth_pct"])])
    return rows


def growth_rows_for_sheet(data: dict[str, list[dict[str, Any]]]) -> list[list[Any]]:
    growth = growth_metrics(data)
    header = [
        "window",
        "period",
        "gmv_cents",
        "gmv_dollars",
        "net_revenue_cents",
        "net_revenue_dollars",
        "gmv_growth_pct",
    ]
    rows: list[list[Any]] = [header]
    for block in ("weekly", "monthly"):
        for item in growth[block]:
            rows.append([_sheet_safe(item.get(col)) for col in header])
    return rows
