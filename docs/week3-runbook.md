# Week 3 Runbook — Sheet + weekly job

**Project:** Yosubi investor metrics pipeline  
**Status:** Scaffold in repo; Google SA + Railway wiring still needs Chef credentials

---

## Pipeline

```
Supabase → extract.py → metrics.py → sheets.py → Google Sheet
                         ↘ api.py (JSON still live)
```

Weekly entrypoint: `python pipeline.py`

---

## 1. Google Cloud + Sheet setup

1. [Google Cloud Console](https://console.cloud.google.com/) → create/select project
2. Enable **Google Sheets API** + **Google Drive API**
3. **IAM → Service Accounts** → create SA → **Keys → Add key → JSON**
4. Create (or open) the investor Google Spreadsheet
5. Share the Sheet with the SA `client_email` as **Editor**
6. Copy spreadsheet ID from the URL:  
   `https://docs.google.com/spreadsheets/d/<GOOGLE_SHEET_ID>/edit`

Docs: [gspread service account auth](https://docs.gspread.org/en/latest/oauth2.html)

---

## 2. Local `.env` (project root)

```
GOOGLE_SHEET_ID=<spreadsheet-id>
GOOGLE_SERVICE_ACCOUNT_FILE=<absolute-path-to.json>
```

Railway alternative: set `GOOGLE_SERVICE_ACCOUNT_JSON` to the full JSON string instead of a file.

---

## 3. Install + dry run

**PowerShell — `C:\Users\Dell\spreadsheet-automation`:**

```powershell
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python pipeline.py
```

Expected tabs overwritten:

| Tab | Contents |
| --- | --- |
| `Summary` | flat metric / value from Week 2 core + users |
| `Growth` | weekly + monthly rollup rows |
| `change_orders` / `tickets` / `ticket_receipts` / `users` / `contractors` | raw dumps |

---

## 4. Weekly scheduling (in-code, no separate Railway service)

The weekly Sheet refresh runs **inside the existing web service** — no second
Railway service, no config-as-code file, no dashboard cron setup at all.

`api.py` starts an [APScheduler](https://apscheduler.readthedocs.io/)
`BackgroundScheduler` on app startup (FastAPI `lifespan`), scheduled by a
cron string read from the `PIPELINE_CRON_SCHEDULE` env var (defaults to
`0 9 * * 5`, i.e. Fridays 09:00 UTC — same format as a standard crontab:
`minute hour day month day_of_week`). On each trigger it calls
`write_pipeline_to_sheet()` from `sheets.py`, the same function `pipeline.py`
calls, and logs the result (or the error, without crashing the web service).

This means:

- As long as the web service is running on Railway, the weekly job runs —
  nothing else to configure there.
- To change the schedule, set `PIPELINE_CRON_SCHEDULE` in the web service's
  **Variables** tab (e.g. `0 14 * * 1` for Mondays 14:00 UTC) and redeploy —
  no code change needed.
- Two extra endpoints exist for visibility/testing (auth'd via `X-API-Key`
  like the other `/metrics/*` routes if `INVESTOR_API_KEY` is set):
  - `POST /pipeline/run` — trigger the same Sheet refresh on demand
  - `GET /pipeline/status` — current cron string + next scheduled run time
- `pipeline.py` / `python pipeline.py` still exists as a standalone one-off
  entrypoint (useful for local dry runs), it's just no longer required for
  the weekly automation.

**Caveat:** if this service is ever scaled to multiple Railway replicas or
multiple uvicorn workers, each process would run its own scheduler and the
Sheet would get refreshed multiple times. Fine at 1 replica (current setup);
revisit (e.g. move back to a single external cron trigger, or add a
lock/leader-election) before scaling up.

---

## 5. Done when

- [x] SA can open the Sheet
- [x] Sheet + web service confirmed working, deployed to Railway
- [x] Weekly refresh automated in-code (APScheduler in `api.py`) — no manual
      Railway cron setup required
- [ ] First scheduled run confirmed clean via `GET /pipeline/status` +
      Railway logs (or trigger early with `POST /pipeline/run`)
- [ ] API still serves `/metrics/*` JSON post-deploy

---

## Still needed from Chef

- Confirm the schedule (currently Fridays 09:00 UTC, via `PIPELINE_CRON_SCHEDULE` default) — say if a different day/time is wanted
