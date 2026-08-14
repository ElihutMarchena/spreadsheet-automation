# Three-Week Plan — Investor Metrics Pipeline

**Project:** Yosubi investor metrics pipeline  
**Baseline:** Weeks 1–2 code complete. Week 3 Sheet/cron scaffolded; SA credentials + live dry run pending.

---

## Already done

| Done | Detail |
| --- | --- |
| Clean rebuild | Old SQL, FastAPI, Sheets, Railway removed |
| Supabase connection | Live reads with secret key |
| `extract.py` | 4 tables, pagination, JSON + counts, error handling |
| Proven against prod | 7 / 33 / 7 / 12 rows last run |
| Local setup | `.venv`, `requirements.txt`, `.env.example`, progress report |

**Current state:** Extract + FastAPI + `metrics.py` live. `sheets.py` / `pipeline.py` / Docker ready; needs Google SA + Sheet ID.

---

## In scope next (Week 1)

| # | Task |
| --- | --- |
| 1 | FastAPI scaffold + local run |
| 2 | Refactor fetch logic out of `extract.py` (shared by CLI + API) |
| 3 | Raw JSON endpoints — `/health`, `/extract` or per-table |
| 4 | Add `ticket_receipts` (revenue source of truth) |
| 5 | Trim stale `.env` vars from old stack |

**Out of scope Week 1:** KPI math, Sheets, cron.

---

## Week 1 — FastAPI layer

**Skip:** Supabase client, pagination, 4-table CLI — done.

| Block | Work |
| --- | --- |
| **Start** | Add FastAPI + uvicorn to `requirements.txt`; basic app skeleton |
| **Mid** | Extract `get_client()`, `fetch_all()`, `TABLES` into shared module; thin CLI wrapper |
| **Mid** | Endpoints returning same data as CLI |
| **End** | Add `ticket_receipts`; verify API row counts match CLI |

**Done when:** HTTP returns same counts as `python extract.py`.

---

## Week 2 — Python analytics

**Skip:** Raw pulls — reuse Week 1 module.

| Block | Work |
| --- | --- |
| **Start** | Define metric list — GMV, take rate, net revenue, growth windows |
| **Mid** | `metrics.py` — pandas on `ticket_receipts` + `change_orders` |
| **Mid** | User/contractor metrics — projects/user, avg spend |
| **End** | Weekly/monthly rollups; spot-check against known-good values |
| **End** | Optional `/metrics/*` routes |

**Done when:** KPIs validated manually; no SQL files.

---

## Week 3 — Sheet + weekly job

| Block | Work |
| --- | --- |
| **Start** | Google SA + target Sheet setup |
| **Mid** | `sheets.py` — raw + summary tabs from Week 2 |
| **Mid** | Railway deploy — API + cron entrypoint |
| **End** | Full pipeline dry run: extract → metrics → Sheet; runbook in `docs/` |

**Done when:** Scheduled job updates Sheet weekly; API still serves JSON.

---

## Progress arc

```
[████████████░░░░░░░░░░░░] Raw extract     ← DONE
[████████████████░░░░░░░░] FastAPI          ← Week 1 DONE
[████████████████████░░░░] Analytics        ← Week 2 DONE
[░░░░░░░░░░░░░░░░░░░░████] Sheet + cron     ← Week 3 IN PROGRESS
```

---

## Open items

- `tickets` vs `ticket_receipts` — resolve in Week 1 (add `ticket_receipts` for revenue)
- Metric list for Week 2 — GMV / take rate / growth first, expand only as needed
- Google SA credentials — verify before Week 3
