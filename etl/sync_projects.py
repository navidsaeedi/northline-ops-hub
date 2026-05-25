"""Merge staging project feeds into conformed projects with dedup governance."""

import re
from typing import Optional

from psycopg2.extras import RealDictCursor


def normalize_code(raw: Optional[str]) -> str:
    if not raw:
        return ""
    return re.sub(r"[^A-Z0-9]", "", str(raw).upper())


def normalize_to_display(code: str, fallback_key: str) -> str:
    """NL2024001 -> NL-2024-001 when fallback does not already look canonical."""
    if fallback_key and "-" in fallback_key:
        return fallback_key
    if len(code) >= 10 and code.startswith("NL"):
        return f"NL-{code[2:6]}-{code[6:9]}"
    return fallback_key or code


def log_duplicate(cur, loser: dict, winner: dict, code: str) -> None:
    cur.execute(
        """
        INSERT INTO duplicate_review
            (source_system, source_key, normalized_code, matched_project_code,
             resolution, detail)
        VALUES (%s, %s, %s, %s, 'merged', %s)
        """,
        (
            loser["src"],
            loser["src_key"],
            code,
            winner["src_key"],
            f"Merged into {winner['src']} record ({winner['src_key']})",
        ),
    )


def merge_projects(conn) -> tuple[int, int]:
    """Returns (merged_count, unmatched_count)."""
    merge_count = 0
    unmatched = 0
    by_code: dict[str, dict] = {}

    def absorb(row: dict, precedence: int) -> None:
        nonlocal merge_count
        code = normalize_code(row["src_key"])
        if not code:
            return
        row["_norm"] = code
        row["_prec"] = precedence
        existing = by_code.get(code)
        if existing is None:
            by_code[code] = row
            return
        if precedence > existing["_prec"]:
            log_duplicate(cur, existing, row, code)
            merge_count += 1
            by_code[code] = row
        else:
            log_duplicate(cur, row, existing, code)
            merge_count += 1

    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(
            """
            SELECT job_id AS src_key, project_name AS name, customer AS customer_name,
                   status, planned_end, budget_usd::numeric AS budget, 'psa' AS src
            FROM stg_psa_projects
            """
        )
        for row in cur.fetchall():
            absorb(row, precedence=3)

        cur.execute(
            """
            SELECT project_num AS src_key, project_title AS name, client AS customer_name,
                   'active' AS status, end_date AS planned_end, budget::numeric AS budget,
                   'spreadsheet' AS src
            FROM stg_spreadsheet_projects
            """
        )
        for row in cur.fetchall():
            absorb(row, precedence=1)

        for code, row in by_code.items():
            if row["src"] == "psa":
                display_code = row["src_key"]
            else:
                display_code = normalize_to_display(code, row["src_key"])

            progress_base = sum(ord(c) for c in code) % 30
            cur.execute(
                """
                INSERT INTO projects (
                    project_code, name, customer_name, status, planned_end,
                    planned_progress_pct, actual_progress_pct, budget_total
                )
                VALUES (%s, %s, %s, %s, %s::date, %s, %s, %s)
                ON CONFLICT (project_code) DO UPDATE SET
                    name = EXCLUDED.name,
                    customer_name = EXCLUDED.customer_name,
                    status = EXCLUDED.status,
                    planned_end = EXCLUDED.planned_end,
                    budget_total = EXCLUDED.budget_total,
                    updated_at = now()
                """,
                (
                    display_code,
                    row["name"],
                    row["customer_name"],
                    row.get("status") or "active",
                    row["planned_end"],
                    55 + progress_base,
                    40 + (progress_base - 5),
                    row["budget"] or 0,
                ),
            )

        cur.execute("SELECT project_code FROM projects")
        known = {normalize_code(r["project_code"]) for r in cur.fetchall()}
        cur.execute("SELECT DISTINCT project_label FROM stg_accounting_costs")
        for row in cur.fetchall():
            label = row["project_label"]
            if normalize_code(label) not in known:
                unmatched += 1
                cur.execute(
                    """
                    INSERT INTO duplicate_review
                        (source_system, source_key, normalized_code, resolution, detail)
                    VALUES ('accounting', %s, %s, 'unmatched', 'Cost row without conformed project')
                    """,
                    (label, normalize_code(label)),
                )

    conn.commit()
    return merge_count, unmatched


def load_costs_and_facts(conn) -> None:
    with conn.cursor() as cur:
        cur.execute("DELETE FROM actual_costs")
        cur.execute("DELETE FROM budget_lines")
        cur.execute("DELETE FROM time_entries")
        cur.execute("DELETE FROM resource_allocations")

        cur.execute(
            """
            INSERT INTO actual_costs (project_id, period_month, category, amount)
            SELECT p.id, s.month::date, s.category, s.amount::numeric
            FROM stg_accounting_costs s
            JOIN projects p
              ON normalize_project_code(p.project_code) = normalize_project_code(s.project_label)
            ON CONFLICT (project_id, period_month, category) DO UPDATE
            SET amount = EXCLUDED.amount
            """
        )

        cur.execute(
            """
            INSERT INTO budget_lines (project_id, category, amount)
            SELECT p.id, cat.category, ROUND(p.budget_total * cat.share, 2)
            FROM projects p
            CROSS JOIN (VALUES
                ('labor', 0.45),
                ('materials', 0.30),
                ('subcontract', 0.15),
                ('travel', 0.10)
            ) AS cat(category, share)
            ON CONFLICT (project_id, category) DO UPDATE
            SET amount = EXCLUDED.amount
            """
        )

        cur.execute(
            """
            INSERT INTO time_entries (project_id, employee_id, week_start, hours, billable)
            SELECT p.id, e.id, w.week_start,
                   (32 + (abs(hashtext(p.project_code || e.employee_code || w.week_start::text)) % 9))::numeric,
                   true
            FROM projects p
            CROSS JOIN employees e
            CROSS JOIN (VALUES ('2025-03-03'::date), ('2025-03-10'::date), ('2025-04-07'::date)) AS w(week_start)
            WHERE e.role IN ('Technician', 'Field Supervisor')
              AND p.project_code LIKE 'NL-2024-%'
            ON CONFLICT DO NOTHING
            """
        )

        cur.execute(
            """
            INSERT INTO resource_allocations (project_id, employee_id, month, allocation_pct)
            SELECT p.id, e.id, '2025-04-01'::date,
                   (20 + (abs(hashtext(p.project_code || e.employee_code)) % 40))::numeric
            FROM projects p
            JOIN employees e ON e.role = 'Project Manager'
            WHERE p.status = 'active'
            ON CONFLICT DO NOTHING
            """
        )
    conn.commit()


def ensure_helper_function(conn) -> None:
    with conn.cursor() as cur:
        cur.execute(
            """
            CREATE OR REPLACE FUNCTION normalize_project_code(raw TEXT)
            RETURNS TEXT AS $$
            BEGIN
                RETURN upper(regexp_replace(raw, '[^A-Z0-9]', '', 'g'));
            END;
            $$ LANGUAGE plpgsql IMMUTABLE;
            """
        )
    conn.commit()
