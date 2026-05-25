"""Executive dashboard — Northline Ops Hub (portfolio simulation)."""

import os
from datetime import datetime

import pandas as pd
import plotly.express as px
import psycopg2
import streamlit as st
from psycopg2.extras import RealDictCursor

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://northline:northline@localhost:5432/northline_ops",
)

st.set_page_config(
    page_title="Northline Executive Hub",
    page_icon="📊",
    layout="wide",
)

st.title("Northline Field Services — Executive Hub")
st.caption("Portfolio simulation · Unified operations data · Not a live client tenant")


@st.cache_resource
def get_connection():
    return psycopg2.connect(DATABASE_URL)


def query(sql: str, params=None) -> pd.DataFrame:
    with get_connection() as conn:
        return pd.read_sql(sql, conn, params=params)


def load_refresh_meta() -> dict:
    df = query(
        """
        SELECT finished_at, status
        FROM etl_runs
        WHERE status = 'success'
        ORDER BY finished_at DESC NULLS LAST
        LIMIT 1
        """
    )
    if df.empty or pd.isna(df.iloc[0]["finished_at"]):
        return {"last_refreshed_at": None, "within_sla": False}
    finished = df.iloc[0]["finished_at"]
    age_min = (datetime.now(finished.tzinfo) - finished.to_pydatetime()).total_seconds() / 60
    return {
        "last_refreshed_at": finished,
        "within_sla": age_min <= 15,
        "age_minutes": round(age_min, 1),
    }


try:
    meta = load_refresh_meta()
    col1, col2, col3, col4 = st.columns(4)

    kpi = query(
        """
        SELECT COUNT(*) AS projects,
               COUNT(*) FILTER (WHERE budget_variance_pct > 10) AS over_budget,
               ROUND(AVG(budget_variance_pct)::numeric, 1) AS avg_variance,
               ROUND(AVG(cpi)::numeric, 2) AS avg_cpi
        FROM kpi_project_health
        """
    ).iloc[0]

    dedup = query("SELECT COUNT(*) AS merges FROM duplicate_review WHERE resolution = 'merged'").iloc[0]

    col1.metric("Active portfolio", int(kpi["projects"]))
    col2.metric("Over budget (>10%)", int(kpi["over_budget"]))
    col3.metric("Duplicate merges (ETL)", int(dedup["merges"]))
    col4.metric("Avg CPI", kpi["avg_cpi"] if kpi["avg_cpi"] else "—")

    if meta["last_refreshed_at"]:
        badge = "🟢" if meta["within_sla"] else "🟠"
        st.info(
            f"{badge} Last warehouse refresh: **{meta['last_refreshed_at']}** "
            f"({meta['age_minutes']} min ago) · Target SLA: 15 min batch"
        )
    else:
        st.warning("No successful ETL run yet. Run: `python etl/run_pipeline.py --init`")

    projects = query(
        """
        SELECT project_code, name, customer_name, budget_total,
               actual_cost_to_date, budget_variance_pct, spi, cpi, status
        FROM kpi_project_health
        ORDER BY budget_variance_pct DESC NULLS LAST
        """
    )

    left, right = st.columns([1.2, 1])
    with left:
        st.subheader("Budget variance by project")
        fig = px.bar(
            projects.head(15),
            x="project_code",
            y="budget_variance_pct",
            color="budget_variance_pct",
            color_continuous_scale="RdYlGn_r",
            labels={"budget_variance_pct": "Variance %"},
        )
        fig.update_layout(showlegend=False, height=400)
        st.plotly_chart(fig, use_container_width=True)

    with right:
        st.subheader("Schedule vs cost performance")
        fig2 = px.scatter(
            projects,
            x="spi",
            y="cpi",
            hover_data=["name", "project_code"],
            color="budget_variance_pct",
            color_continuous_scale="RdYlGn_r",
            labels={"spi": "SPI (proxy)", "cpi": "CPI"},
        )
        fig2.update_layout(height=400)
        st.plotly_chart(fig2, use_container_width=True)

    st.subheader("Portfolio risk — projects over 10% budget")
    st.dataframe(
        projects[projects["budget_variance_pct"] > 10][
            [
                "project_code",
                "name",
                "customer_name",
                "budget_total",
                "actual_cost_to_date",
                "budget_variance_pct",
            ]
        ],
        use_container_width=True,
        hide_index=True,
    )

    util = query("SELECT role, month, utilization_pct FROM kpi_utilization ORDER BY month, role")
    st.subheader("Resource utilization by role")
    fig3 = px.bar(util, x="month", y="utilization_pct", color="role", barmode="group")
    st.plotly_chart(fig3, use_container_width=True)

    with st.expander("Data governance — duplicate review log"):
        st.dataframe(
            query(
                """
                SELECT source_system, source_key, normalized_code,
                       matched_project_code, resolution, detail, created_at
                FROM duplicate_review
                ORDER BY created_at DESC
                LIMIT 50
                """
            ),
            use_container_width=True,
            hide_index=True,
        )

except psycopg2.OperationalError:
    st.error(
        "Cannot connect to PostgreSQL. Start the database and run the pipeline:\n\n"
        "```\ndocker compose up -d\npython etl/run_pipeline.py --init\n```"
    )
