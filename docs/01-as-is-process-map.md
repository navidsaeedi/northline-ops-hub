# As-Is process map — Northline Field Services

**Portfolio simulation** · Baseline before unified data hub

## Actors

| Actor | Systems used |
|-------|----------------|
| Project managers | PSA (projects, milestones), email |
| Field supervisors | Spreadsheet tracker (weekly upload) |
| Finance | Accounting export (CSV), manual VLOOKUP to PSA codes |
| Executives | Monday slide deck built from finance + PM inputs |

## Quote-to-cash (As-Is)

```mermaid
flowchart LR
  A[Sales wins job] --> B[PM creates PSA project]
  B --> C[Finance opens cost center manually]
  C --> D[Ops adds row to spreadsheet]
  D --> E{Codes match?}
  E -->|Often no| F[Manual reconciliation]
  E -->|Yes| G[Weekly exec pack]
  F --> G
```

## Pain points (measured in discovery workshops)

1. **Three project identifiers** — PSA `job_id`, spreadsheet `Project #`, accounting `CC-####` with weak crosswalk.
2. **Duplicate creation** — Same customer job entered in PSA and spreadsheet when PM turnover occurs (~8–12% of active jobs in sample audit).
3. **Stale executive view** — Pack compiled Monday AM; data reflects Friday exports at best (36–48h lag).
4. **No variance automation** — Budget vs actual requires finance pivot tables; utilization not computed consistently.

## To-Be summary

Single conformed `project_code`, staging → merge → warehouse, scheduled ETL, KPI SQL layer, executive dashboard. See [02-to-be-architecture.md](02-to-be-architecture.md).
