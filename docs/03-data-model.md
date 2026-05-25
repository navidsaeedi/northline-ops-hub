# Data model — Northline Ops Hub

## Grain definitions

| Entity | Grain | Natural key |
|--------|-------|-------------|
| `projects` | One row per job | `project_code` |
| `budget_lines` | One row per project × cost category | `(project_id, category)` |
| `actual_costs` | One row per project × month × category | `(project_id, period_month, category)` |
| `time_entries` | One row per employee × project × week | `(employee_id, project_id, week_start)` |
| `resource_allocations` | Planned FTE % by project × month | `(project_id, employee_id, month)` |

## ER diagram (conformed layer)

```mermaid
erDiagram
  departments ||--o{ employees : employs
  departments ||--o{ cost_centers : owns
  cost_centers ||--o{ projects : funds
  projects ||--o{ budget_lines : has
  projects ||--o{ actual_costs : incurs
  projects ||--o{ time_entries : logs
  employees ||--o{ time_entries : submits
  projects ||--o{ resource_allocations : plans
  employees ||--o{ resource_allocations : assigned

  projects {
    uuid id PK
    text project_code UK
    text name
    text status
    date planned_end
    numeric budget_total
  }
```

## Staging & deduplication

**Staging tables** mirror source column names (`stg_psa_projects`, `stg_spreadsheet_projects`, `stg_accounting_costs`).

**Duplicate detection rules:**

1. Normalized `project_code` = upper(trim(regexp_replace(code, '[^A-Z0-9]', '', 'g')))
2. If multiple staging rows map to same normalized code → `duplicate_review` with `resolution = merged`
3. Spreadsheet-only rows without PSA match but matching customer + similar name → flagged `possible_duplicate`

**Merge precedence:** PSA > Accounting alias > Spreadsheet (documented in `etl/sync_projects.py`).

## Integrity constraints

- All fact tables require valid `project_id` FK
- `budget_total` on project = sum of `budget_lines.amount` after load (validated in pipeline)
- Orphan accounting costs without project match → `duplicate_review` status `unmatched`

See [`db/schema.sql`](../db/schema.sql) for DDL.
