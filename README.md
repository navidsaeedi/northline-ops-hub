# Northline Ops Hub

**Portfolio simulation** — a demonstrator for unified operations data integration (ERP-style reporting layer). This is not a live client system; it models patterns from mid-market field-services integrations.

## Company context

**Northline Field Services** (~120 employees): project delivery in Ops, financials in accounting exports, time in a PSA tool. Before integration, project codes disagreed across systems, duplicate rows were common, and executive packs were rebuilt manually every Monday (36–48 hours stale).

## What this repo proves

| Capability | Where |
|------------|--------|
| As-Is / To-Be process mapping | [`docs/01-as-is-process-map.md`](docs/01-as-is-process-map.md) |
| Integration architecture | [`docs/02-to-be-architecture.md`](docs/02-to-be-architecture.md) |
| Relational model + dedup design | [`docs/03-data-model.md`](docs/03-data-model.md) |
| KPI definitions + SQL | [`docs/04-kpi-dictionary.md`](docs/04-kpi-dictionary.md) |
| Upwork-ready case study copy | [`UPWORK_PORTFOLIO.md`](UPWORK_PORTFOLIO.md) |
| Messy → clean ETL | [`etl/`](etl/) |
| Executive dashboard | [`dashboard/app.py`](dashboard/app.py) |
| Read API | [`api/main.py`](api/main.py) |

## Quick start

```bash
# 1. Start Postgres
docker compose up -d

# 2. Python env
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 3. Configure DB (defaults match docker-compose)
cp .env.example .env

# 4. Initialize schema + run ETL from source exports
python etl/run_pipeline.py --init

# 5. Dashboard (reads warehouse directly)
streamlit run dashboard/app.py

# 6. Optional API
uvicorn api.main:app --reload --port 8000
```

After ETL, inspect [`reports/dedup_summary.json`](reports/dedup_summary.json) and [`reports/pipeline_summary.json`](reports/pipeline_summary.json).

## Measured outcomes (demo dataset)

- **Single project registry**: conformed `projects` table with unique `project_code` after ETL merge
- **Duplicate reduction**: source exports contain intentional collisions; ETL logs merges in `duplicate_review`
- **Reporting latency**: batch pipeline designed for 15-minute refresh (see `etl_runs`); dashboard shows `last_refreshed_at`
- **Executive visibility**: budget variance, schedule slip proxy, utilization — see KPI dictionary

## Stack

PostgreSQL 16 · Python 3.11+ · FastAPI · Streamlit · Docker Compose

## License

MIT — use as a portfolio template; attribute if forked.
