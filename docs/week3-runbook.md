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

## 4. Railway

**Web service** — already deployed, uses `railway.toml` (start: `uvicorn api:app --host 0.0.0.0 --port $PORT`).

**Cron service** — add as a second service in the same Railway project. Railway's
Config-as-code (`railway.toml`/`.json`) is deprecated and new services can no
longer opt into it as of 2026-08-28, so this is set directly in the dashboard
instead of a config file:

1. Project → **New Service** → **GitHub Repo** → pick this same repo
2. Service **Settings → Deploy → Start Command** → `python pipeline.py`
3. Service **Settings → Cron Schedule** → `0 9 * * 5` (Fridays 09:00 UTC — edit
   this crontab string directly to change day/time)
4. Service **Variables** → either copy the same env vars as the web service, or
   add them to the web service first and reference them here with
   `${{web-service-name.VAR_NAME}}` so there's one source of truth
   Required: `SUPABASE_URL`, `SUPABASE_KEY`, `GOOGLE_SHEET_ID`, `GOOGLE_SERVICE_ACCOUNT_JSON` (+ optional `INVESTOR_API_KEY`)
5. Deploy once manually to confirm it runs clean, then let the cron schedule
   take over — a cron service's container starts, runs `python pipeline.py`
   to completion, and exits until the next trigger. (Railway requires the
   process to actually exit when done — `pipeline.py`'s `main()` does this
   already.)

---

## 5. Done when

- [x] SA can open the Sheet
- [x] Sheet + web service confirmed working, deployed to Railway
- [ ] Cron service added and first scheduled run completes clean
- [ ] API still serves `/metrics/*` JSON post-deploy

---

## Still needed from Chef

- Confirm cron day/time (currently set to Fridays 09:00 UTC in `railway.cron.toml` — change the `cronSchedule` string there if a different slot is wanted)
