"""FastAPI app for the investor metrics pipeline."""
from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager
from typing import Any
from zoneinfo import ZoneInfo

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from extract import extract_tables, get_client
from metrics import core_metrics, growth_metrics, summary_metrics, user_contractor_metrics
from sheets import write_pipeline_to_sheet

logger = logging.getLogger("investor_metrics.scheduler")

# Weekly Sheet refresh, in-process — no separate Railway cron service needed.
# Runs as long as this web service is up. Set via env so the schedule can be
# changed without a code deploy; defaults to Fridays 09:00 UTC.
PIPELINE_CRON = os.getenv("PIPELINE_CRON_SCHEDULE", "0 9 * * 5")

scheduler = BackgroundScheduler(timezone=ZoneInfo("UTC"))


def run_scheduled_pipeline() -> None:
    try:
        result = write_pipeline_to_sheet()
        if result.get("errors"):
            logger.error("Scheduled pipeline run had table errors: %s", result["errors"])
        else:
            logger.info("Scheduled pipeline run complete: %s", result.get("tab_sizes"))
    except Exception:
        logger.exception("Scheduled pipeline run failed")


@asynccontextmanager
async def lifespan(_: FastAPI):
    minute, hour, day, month, day_of_week = PIPELINE_CRON.split()
    scheduler.add_job(
        run_scheduled_pipeline,
        trigger=CronTrigger(
            minute=minute,
            hour=hour,
            day=day,
            month=month,
            day_of_week=day_of_week,
            timezone=ZoneInfo("UTC"),
        ),
        id="weekly_sheet_refresh",
        replace_existing=True,
    )
    scheduler.start()
    logger.info("Pipeline scheduler started (cron: %s UTC)", PIPELINE_CRON)
    yield
    scheduler.shutdown(wait=False)


app = FastAPI(title="Yosubi Investor Metrics", lifespan=lifespan)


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


@app.post("/pipeline/run", dependencies=[Depends(require_api_key)])
def pipeline_run() -> dict[str, Any]:
    """Manually trigger the same Sheet refresh the weekly scheduler runs."""
    return write_pipeline_to_sheet()


@app.get("/pipeline/status", dependencies=[Depends(require_api_key)])
def pipeline_status() -> dict[str, Any]:
    job = scheduler.get_job("weekly_sheet_refresh")
    return {
        "cron": PIPELINE_CRON,
        "next_run_time": str(job.next_run_time) if job else None,
    }
