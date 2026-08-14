"""Push raw extract + Week 2 metrics into Google Sheets."""
from __future__ import annotations

import json
import math
import os
from typing import Any

import gspread
from dotenv import load_dotenv
from gspread.exceptions import WorksheetNotFound

from extract import TABLES, extract_tables, get_client
from metrics import growth_rows_for_sheet, summary_rows_for_sheet


def _service_account() -> gspread.Client:
    load_dotenv()
    path = os.getenv("GOOGLE_SERVICE_ACCOUNT_FILE")
    raw = os.getenv("GOOGLE_SERVICE_ACCOUNT_JSON")
    if path:
        return gspread.service_account(filename=path)
    if raw:
        return gspread.service_account_from_dict(json.loads(raw))
    raise RuntimeError(
        "Set GOOGLE_SERVICE_ACCOUNT_FILE or GOOGLE_SERVICE_ACCOUNT_JSON in .env"
    )


def _open_spreadsheet(gc: gspread.Client) -> gspread.Spreadsheet:
    sheet_id = os.getenv("GOOGLE_SHEET_ID")
    sheet_name = os.getenv("GOOGLE_SHEET_NAME")
    if sheet_id:
        return gc.open_by_key(sheet_id)
    if sheet_name:
        return gc.open(sheet_name)
    raise RuntimeError("Set GOOGLE_SHEET_ID or GOOGLE_SHEET_NAME in .env")


def _ensure_worksheet(
    spreadsheet: gspread.Spreadsheet, title: str, rows: int = 1000, cols: int = 26
) -> gspread.Worksheet:
    try:
        return spreadsheet.worksheet(title)
    except WorksheetNotFound:
        return spreadsheet.add_worksheet(title=title, rows=rows, cols=cols)


def _rows_from_dicts(records: list[dict[str, Any]]) -> list[list[Any]]:
    if not records:
        return [["(empty)"]]
    keys: list[str] = []
    seen: set[str] = set()
    for record in records:
        for key in record:
            if key not in seen:
                seen.add(key)
                keys.append(key)
    out: list[list[Any]] = [keys]
    for record in records:
        out.append([_cell(record.get(key)) for key in keys])
    return out


def _cell(value: Any) -> Any:
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        return json.dumps(value, default=str)
    if isinstance(value, float) and not math.isfinite(value):
        return ""
    return value


def write_pipeline_to_sheet(
    data: dict[str, list[dict[str, Any]]] | None = None,
) -> dict[str, Any]:
    """Extract (if needed) and overwrite Summary / Growth / raw tabs."""
    if data is None:
        client = get_client()
        data, counts, errors = extract_tables(client)
    else:
        counts = {table: len(data.get(table, [])) for table in TABLES}
        errors = {}

    gc = _service_account()
    spreadsheet = _open_spreadsheet(gc)

    summary_values = summary_rows_for_sheet(data)
    growth_values = growth_rows_for_sheet(data)

    summary_ws = _ensure_worksheet(spreadsheet, "Summary")
    summary_ws.clear()
    summary_ws.update(range_name="A1", values=summary_values)

    growth_ws = _ensure_worksheet(spreadsheet, "Growth")
    growth_ws.clear()
    growth_ws.update(range_name="A1", values=growth_values)

    tab_sizes: dict[str, int] = {
        "Summary": max(len(summary_values) - 1, 0),
        "Growth": max(len(growth_values) - 1, 0),
    }

    for table in TABLES:
        ws = _ensure_worksheet(spreadsheet, table)
        ws.clear()
        rows = _rows_from_dicts(data.get(table, []))
        ws.update(range_name="A1", values=rows)
        tab_sizes[table] = max(len(rows) - 1, 0)

    return {
        "spreadsheet_id": spreadsheet.id,
        "spreadsheet_url": spreadsheet.url,
        "counts": counts,
        "errors": errors,
        "tab_sizes": tab_sizes,
    }


def main() -> None:
    result = write_pipeline_to_sheet()
    print(json.dumps(result, indent=2, default=str))
    if result.get("errors"):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
