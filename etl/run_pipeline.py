#!/usr/bin/env python3
"""Initialize schema, load staging from CSV, merge to conformed layer, write reports."""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import psycopg2

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from etl.config import (  # noqa: E402
    REPORTS_DIR,
    SCHEMA_PATH,
    SEED_REFERENCE_PATH,
    SOURCES_DIR,
    DATABASE_URL,
)
from etl.generate_sources import main as generate_sources  # noqa: E402
from etl.sync_projects import (  # noqa: E402
    ensure_helper_function,
    load_costs_and_facts,
    merge_projects,
)


def connect():
    return psycopg2.connect(DATABASE_URL)


def run_sql_file(conn, path: Path) -> None:
    sql = path.read_text()
    with conn.cursor() as cur:
        cur.execute(sql)
    conn.commit()


def init_schema(conn) -> None:
    run_sql_file(conn, SCHEMA_PATH)
    run_sql_file(conn, SEED_REFERENCE_PATH)
    ensure_helper_function(conn)


def truncate_staging(conn) -> None:
    with conn.cursor() as cur:
        cur.execute("TRUNCATE stg_psa_projects, stg_spreadsheet_projects, stg_accounting_costs RESTART IDENTITY")
        cur.execute("TRUNCATE duplicate_review CASCADE")
    conn.commit()


def load_staging(conn) -> int:
    total = 0
    mappings = [
        ("psa_projects_export.csv", "stg_psa_projects",
         ["job_id", "project_name", "customer", "status", "planned_end", "budget_usd"]),
        ("spreadsheet_projects.csv", "stg_spreadsheet_projects",
         ["project_num", "project_title", "client", "pm_notes", "end_date", "budget"]),
        ("accounting_costs_export.csv", "stg_accounting_costs",
         ["cc_code", "project_label", "month", "category", "amount"]),
    ]
    for filename, table, cols in mappings:
        path = SOURCES_DIR / filename
        if not path.exists():
            raise FileNotFoundError(f"Missing source file: {path}. Run with --init-sources first.")
        df = pd.read_csv(path)
        total += len(df)
        cols_sql = ", ".join(cols)
        placeholders = ", ".join(["%s"] * len(cols))
        with conn.cursor() as cur:
            for row in df.itertuples(index=False, name=None):
                cur.execute(
                    f"INSERT INTO {table} ({cols_sql}) VALUES ({placeholders})",
                    row,
                )
    conn.commit()
    return total


def start_run(conn, name: str):
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO etl_runs (pipeline_name, status) VALUES (%s, 'running') RETURNING id",
            (name,),
        )
        run_id = cur.fetchone()[0]
    conn.commit()
    return run_id


def finish_run(conn, run_id, status, rows_staged, rows_merged, rows_rejected, message=""):
    with conn.cursor() as cur:
        cur.execute(
            """
            UPDATE etl_runs SET finished_at = %s, status = %s,
                rows_staged = %s, rows_merged = %s, rows_rejected = %s, message = %s
            WHERE id = %s
            """,
            (datetime.now(timezone.utc), status, rows_staged, rows_merged, rows_rejected, message, run_id),
        )
    conn.commit()


def write_reports(conn, rows_staged: int, rows_merged: int, rows_rejected: int) -> None:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    with conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM projects")
        project_count = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM duplicate_review WHERE resolution = 'merged'")
        merged = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM duplicate_review WHERE resolution = 'unmatched'")
        unmatched = cur.fetchone()[0]
        cur.execute(
            """
            SELECT COUNT(*) FROM kpi_project_health WHERE budget_variance_pct > 10
            """
        )
        over_budget = cur.fetchone()[0]
        cur.execute(
            "SELECT COUNT(DISTINCT project_code) FROM projects"
        )
        unique_codes = cur.fetchone()[0]

    dedup = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "staging_rows": rows_staged,
        "duplicate_merges_logged": merged,
        "unmatched_accounting_rows": unmatched,
        "conformed_projects": project_count,
        "unique_project_codes": unique_codes,
        "duplicate_code_violations": max(0, project_count - unique_codes),
        "note": "Portfolio demo — intentional duplicates in source CSVs",
    }
    pipeline = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "rows_staged": rows_staged,
        "rows_merged": rows_merged,
        "rows_rejected": rows_rejected,
        "projects_over_10pct_budget": over_budget,
        "reporting_sla_minutes": 15,
    }
    (REPORTS_DIR / "dedup_summary.json").write_text(json.dumps(dedup, indent=2))
    (REPORTS_DIR / "pipeline_summary.json").write_text(json.dumps(pipeline, indent=2))


def run_pipeline(conn, init: bool = False) -> None:
    if init:
        init_schema(conn)

    if not list(SOURCES_DIR.glob("*.csv")):
        generate_sources()

    ensure_helper_function(conn)
    truncate_staging(conn)
    run_id = start_run(conn, "northline_full_load")
    try:
        rows_staged = load_staging(conn)
        merged, unmatched = merge_projects(conn)
        load_costs_and_facts(conn)
        finish_run(conn, run_id, "success", rows_staged, merged, unmatched, "OK")
        write_reports(conn, rows_staged, merged, unmatched)
        print("Pipeline completed successfully.")
        print(f"  Staged: {rows_staged}  Merged duplicates: {merged}  Unmatched: {unmatched}")
        print(f"  Reports: {REPORTS_DIR}")
    except Exception as exc:
        finish_run(conn, run_id, "failed", 0, 0, 0, str(exc))
        raise


def main():
    parser = argparse.ArgumentParser(description="Northline Ops Hub ETL")
    parser.add_argument("--init", action="store_true", help="Apply schema + reference seed")
    parser.add_argument("--init-sources", action="store_true", help="Regenerate CSV exports only")
    args = parser.parse_args()

    if args.init_sources:
        generate_sources()
        return

    try:
        conn = connect()
    except psycopg2.OperationalError as e:
        print("Could not connect to Postgres. Start with: docker compose up -d")
        print(f"  {e}")
        sys.exit(1)

    run_pipeline(conn, init=args.init)
    conn.close()


if __name__ == "__main__":
    main()
