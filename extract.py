"""Pull every row from the core tables and print counts + row data."""
from __future__ import annotations

import json
import os
import sys

from dotenv import load_dotenv
from supabase import Client, create_client

TABLES = ("change_orders", "tickets", "ticket_receipts", "users", "contractors")
PAGE_SIZE = 1000


def get_client() -> Client:
    load_dotenv()
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_KEY")
    if not url or not key:
        print("Missing SUPABASE_URL or SUPABASE_KEY in .env", file=sys.stderr)
        sys.exit(1)
    return create_client(url, key)


def fetch_all(client: Client, table: str) -> list[dict]:
    rows: list[dict] = []
    start = 0
    while True:
        end = start + PAGE_SIZE - 1
        response = client.table(table).select("*").range(start, end).execute()
        batch = response.data or []
        rows.extend(batch)
        if len(batch) < PAGE_SIZE:
            break
        start += PAGE_SIZE
    return rows


def extract_tables(
    client: Client, table_names: tuple[str, ...] = TABLES
) -> tuple[dict[str, list[dict]], dict[str, int], dict[str, str]]:
    data: dict[str, list[dict]] = {}
    counts: dict[str, int] = {}
    errors: dict[str, str] = {}

    for table in table_names:
        try:
            rows = fetch_all(client, table)
            data[table] = rows
            counts[table] = len(rows)
        except Exception as exc:
            data[table] = []
            counts[table] = -1
            errors[table] = str(exc)

    return data, counts, errors


def main() -> None:
    client = get_client()
    data, counts, errors = extract_tables(client)

    print("Extracting tables...\n")
    for table in TABLES:
        if counts[table] < 0:
            print(f"{table}: FAILED — {errors[table]}\n")
            continue
        print(f"{'=' * 60}")
        print(f"{table}: {counts[table]} rows")
        print(f"{'=' * 60}")
        print(json.dumps(data[table], indent=2, default=str))
        print()

    print(f"{'=' * 60}")
    print("Summary")
    print(f"{'=' * 60}")
    for table in TABLES:
        count = counts[table]
        if count < 0:
            print(f"{table + ':':<16} FAILED")
        else:
            print(f"{table + ':':<16} {count:>6} rows")
    failures = len(errors)
    print(f"\n{'failures:':<16} {failures:>6}")
    if failures:
        sys.exit(1)


if __name__ == "__main__":
    main()
