"""FastAPI app for the investor metrics pipeline."""
from __future__ import annotations

import os
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from extract import extract_tables, get_client
from metrics import core_metrics, growth_metrics, summary_metrics, user_contractor_metrics

app = FastAPI(title="Yosubi Investor Metrics")


class CountsResponse(BaseModel):
    counts: dict[str, int]
    failures: int
    errors: dict[str, str] = Field(default_factory=dict)


class ExtractResponse(CountsResponse):
    data: dict[str, list[dict[str, Any]]]


class CoreMetricsResponse(BaseModel):
    users_total: int
    contractors_total: int
    tickets_total: int
    ticket_receipts_total: int
    change_orders_total: int
    ticket_subtotal_cents: int
    ticket_service_fee_cents: int
    paid_change_orders_cents: int
    gmv_cents: int
    gmv_dollars: float
    net_revenue_cents: int
    net_revenue_dollars: float
    take_rate_pct: float | None


def require_api_key(x_api_key: str | None = Header(default=None)) -> None:
    expected = os.getenv("INVESTOR_API_KEY")
    if not expected:
        return
    if x_api_key != expected:
        raise HTTPException(status_code=401, detail="Invalid API key")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/counts", response_model=CountsResponse, dependencies=[Depends(require_api_key)])
def counts() -> CountsResponse:
    client = get_client()
    _, table_counts, errors = extract_tables(client)
    return CountsResponse(counts=table_counts, failures=len(errors), errors=errors)


@app.get("/extract", response_model=ExtractResponse, dependencies=[Depends(require_api_key)])
def extract() -> ExtractResponse:
    client = get_client()
    data, table_counts, errors = extract_tables(client)
    return ExtractResponse(
        data=data,
        counts=table_counts,
        failures=len(errors),
        errors=errors,
    )


@app.get(
    "/metrics/core",
    response_model=CoreMetricsResponse,
    dependencies=[Depends(require_api_key)],
)
def metrics_core() -> CoreMetricsResponse:
    client = get_client()
    data, _, _ = extract_tables(client)
    return CoreMetricsResponse(**core_metrics(data))


@app.get("/metrics/growth", dependencies=[Depends(require_api_key)])
def metrics_growth() -> dict[str, Any]:
    client = get_client()
    data, _, _ = extract_tables(client)
    return growth_metrics(data)


@app.get("/metrics/users", dependencies=[Depends(require_api_key)])
def metrics_users() -> dict[str, Any]:
    client = get_client()
    data, _, _ = extract_tables(client)
    return user_contractor_metrics(data)


@app.get("/metrics/summary", dependencies=[Depends(require_api_key)])
def metrics_summary() -> dict[str, Any]:
    client = get_client()
    data, _, _ = extract_tables(client)
    return summary_metrics(data)
