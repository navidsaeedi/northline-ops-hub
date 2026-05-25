# To-Be architecture — Northline Ops Hub

## System context

```mermaid
flowchart TB
  subgraph sources [Source systems - simulated exports]
    PSA[PSA export CSV]
    XLS[Ops spreadsheet CSV]
    FIN[Accounting costs CSV]
  end

  subgraph platform [Northline Ops Hub]
    STG[Staging tables]
    ETL[Python ETL - idempotent upsert]
    WH[(PostgreSQL warehouse)]
    KPI[KPI SQL views]
    API[FastAPI read layer]
    DASH[Streamlit executive dashboard]
  end

  PSA --> STG
  XLS --> STG
  FIN --> STG
  STG --> ETL
  ETL --> WH
  WH --> KPI
  KPI --> DASH
  KPI --> API
```

## Integration principles

| Principle | Implementation |
|-----------|------------------|
| ERP as system of record (conceptual) | Conformed `projects` + `cost_centers` mirror ERP grain |
| Idempotent loads | Upsert on `project_code`; `etl_runs` audit |
| Data integrity | FK from facts to `projects`; rejected rows in `duplicate_review` |
| Near-real-time exec view | 15-minute batch cadence (cron: `*/15 * * * * python etl/run_pipeline.py`) |
| Separation of concerns | Sources → staging → conformed → presentation (views/dashboard) |

## Deployment (demo)

- **Database:** PostgreSQL 16 via Docker Compose
- **ETL:** Python on scheduler or manual `run_pipeline.py`
- **Consumption:** Streamlit (primary), FastAPI (optional integrations)

## Security note (production pattern)

Production would add: VPC-private DB, IAM/service accounts per source, column-level masking for HR costs, and read-only BI roles. Omitted in this portfolio build for simplicity.
