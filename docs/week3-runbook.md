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

1. New project from this repo (uses `Dockerfile`)
2. **Web service** start: `uvicorn api:app --host 0.0.0.0 --port $PORT`
3. **Cron service** (or scheduled job) start: `python pipeline.py`  
   Schedule: `0 9 * * 5` (Friday 09:00 UTC)
4. Set env vars: Supabase + `GOOGLE_SHEET_ID` + `GOOGLE_SERVICE_ACCOUNT_JSON` (+ optional `INVESTOR_API_KEY`)

`railway.toml` is a starting point; adjust builder/cron in the Railway UI if the project uses Nixpacks instead of Docker.

---

## 5. Done when

- [ ] SA can open the Sheet
- [ ] `python pipeline.py` fills Summary + Growth + raw tabs
- [ ] Cron runs weekly
- [ ] API still serves `/metrics/*` JSON

---

## Still needed from Chef

- SA JSON path or Railway JSON secret
- Target `GOOGLE_SHEET_ID`
- Confirm cron timezone / day
