# Week 2 Report — Investor Analytics

**Project:** Yosubi investor metrics pipeline  
**Focus:** Python KPIs on top of Week 1 extract/API  
**Status:** Week 2 complete (code); spot-check numbers locally

---

## What was built

1. **`metrics.py`** (pandas)
   - Core revenue KPIs
   - Weekly / monthly growth rollups
   - User / contractor engagement metrics
   - Sheet-ready row helpers for Week 3

2. **API routes**
   - `GET /metrics/core` — totals (GMV, take rate, net revenue, counts)
   - `GET /metrics/growth` — weekly + monthly series + latest growth %
   - `GET /metrics/users` — projects/user, avg spend, active parties
   - `GET /metrics/summary` — all three blocks

3. **Deps**
   - `pandas` added to `requirements.txt`

---

## Metrics added

| Metric | Source |
| --- | --- |
| GMV (cents / dollars) | ticket subtotals + paid change orders |
| Take rate % | service fees / ticket subtotals |
| Net revenue (cents / dollars) | service fees |
| Ticket / receipt / CO / user / contractor counts | table lengths |
| Weekly GMV + MoM-style growth % | resample `W-MON` |
| Monthly GMV + growth % | resample month start |
| Projects per user | tickets / users |
| Tickets per contractor | tickets / contractors |
| Avg ticket spend | mean receipt/ticket subtotal |
| Avg spend per user | sum subtotals / users |
| Active users / contractors with tickets | distinct IDs on tickets |

---

## How to run

**PowerShell — project root `C:\Users\Dell\spreadsheet-automation`:**

```powershell
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn api:app --reload
```

Spot-check: `GET /metrics/summary` vs known-good investor totals.

---

## Next (Week 3 — started)

- Google SA + Sheet env vars
- `sheets.py` + `pipeline.py`
- Railway Dockerfile / cron
- See `docs/week3-runbook.md`
