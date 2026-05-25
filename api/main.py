"""Read-only API over Northline warehouse KPIs."""

import os
from datetime import datetime

import psycopg2
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from psycopg2.extras import RealDictCursor

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://northline:northline@localhost:5432/northline_ops",
)

app = FastAPI(
    title="Northline Ops Hub API",
    description="Portfolio simulation — executive metrics read layer",
    version="1.0.0",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET"],
    allow_headers=["*"],
)


def get_conn():
    try:
        return psycopg2.connect(DATABASE_URL)
    except psycopg2.OperationalError as exc:
        raise HTTPException(status_code=503, detail=f"Database unavailable: {exc}") from exc


@app.get("/health")
def health():
    return {"status": "ok", "service": "northline-ops-hub"}


@app.get("/meta/refresh")
def last_refresh():
    with get_conn() as conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(
            """
            SELECT finished_at, status, message
            FROM etl_runs
            WHERE status = 'success'
            ORDER BY finished_at DESC NULLS LAST
            LIMIT 1
            """
        )
        row = cur.fetchone()
    if not row or not row["finished_at"]:
        return {"last_refreshed_at": None, "status": "no_runs"}
    finished = row["finished_at"]
    age_min = (datetime.now(finished.tzinfo) - finished).total_seconds() / 60
    return {
        "last_refreshed_at": finished.isoformat(),
        "age_minutes": round(age_min, 1),
        "within_sla_15m": age_min <= 15,
    }


@app.get("/kpi/portfolio")
def portfolio_kpis():
    with get_conn() as conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(
            """
            SELECT COUNT(*) AS project_count,
                   COUNT(*) FILTER (WHERE budget_variance_pct > 10) AS over_budget_count,
                   ROUND(AVG(budget_variance_pct)::numeric, 1) AS avg_variance_pct,
                   ROUND(AVG(spi)::numeric, 2) AS avg_spi,
                   ROUND(AVG(cpi)::numeric, 2) AS avg_cpi
            FROM kpi_project_health
            """
        )
        return cur.fetchone()


@app.get("/kpi/projects")
def project_health(limit: int = 50):
    with get_conn() as conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(
            """
            SELECT project_code, name, customer_name, status,
                   budget_total, actual_cost_to_date, budget_variance_pct, spi, cpi
            FROM kpi_project_health
            ORDER BY budget_variance_pct DESC NULLS LAST
            LIMIT %s
            """,
            (limit,),
        )
        return cur.fetchall()


@app.get("/kpi/utilization")
def utilization():
    with get_conn() as conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(
            "SELECT role, month, utilization_pct FROM kpi_utilization ORDER BY month, role"
        )
        return cur.fetchall()
