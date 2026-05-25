-- Northline Ops Hub — warehouse DDL

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- Reference data
CREATE TABLE IF NOT EXISTS departments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS cost_centers (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    department_id UUID REFERENCES departments(id)
);

CREATE TABLE IF NOT EXISTS employees (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    employee_code TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL,
    role TEXT NOT NULL,
    department_id UUID REFERENCES departments(id),
    hourly_rate NUMERIC(10,2) NOT NULL DEFAULT 0
);

-- Conformed dimensions & facts
CREATE TABLE IF NOT EXISTS projects (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    customer_name TEXT,
    status TEXT NOT NULL DEFAULT 'active',
    cost_center_id UUID REFERENCES cost_centers(id),
    planned_start DATE,
    planned_end DATE,
    planned_progress_pct NUMERIC(5,2) NOT NULL DEFAULT 0,
    actual_progress_pct NUMERIC(5,2) NOT NULL DEFAULT 0,
    budget_total NUMERIC(14,2) NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS budget_lines (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    category TEXT NOT NULL,
    amount NUMERIC(14,2) NOT NULL,
    UNIQUE (project_id, category)
);

CREATE TABLE IF NOT EXISTS actual_costs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    period_month DATE NOT NULL,
    category TEXT NOT NULL,
    amount NUMERIC(14,2) NOT NULL,
    UNIQUE (project_id, period_month, category)
);

CREATE TABLE IF NOT EXISTS time_entries (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    employee_id UUID NOT NULL REFERENCES employees(id),
    week_start DATE NOT NULL,
    hours NUMERIC(8,2) NOT NULL,
    billable BOOLEAN NOT NULL DEFAULT true,
    UNIQUE (employee_id, project_id, week_start)
);

CREATE TABLE IF NOT EXISTS resource_allocations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    employee_id UUID NOT NULL REFERENCES employees(id),
    month DATE NOT NULL,
    allocation_pct NUMERIC(5,2) NOT NULL,
    UNIQUE (project_id, employee_id, month)
);

-- Staging
CREATE TABLE IF NOT EXISTS stg_psa_projects (
    row_id SERIAL PRIMARY KEY,
    job_id TEXT,
    project_name TEXT,
    customer TEXT,
    status TEXT,
    planned_end TEXT,
    budget_usd TEXT,
    loaded_at TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE IF NOT EXISTS stg_spreadsheet_projects (
    row_id SERIAL PRIMARY KEY,
    project_num TEXT,
    project_title TEXT,
    client TEXT,
    pm_notes TEXT,
    end_date TEXT,
    budget TEXT,
    loaded_at TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE IF NOT EXISTS stg_accounting_costs (
    row_id SERIAL PRIMARY KEY,
    cc_code TEXT,
    project_label TEXT,
    month TEXT,
    category TEXT,
    amount TEXT,
    loaded_at TIMESTAMPTZ DEFAULT now()
);

-- Governance
CREATE TABLE IF NOT EXISTS duplicate_review (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source_system TEXT NOT NULL,
    source_key TEXT,
    normalized_code TEXT,
    matched_project_code TEXT,
    resolution TEXT NOT NULL,
    detail TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS etl_runs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    pipeline_name TEXT NOT NULL,
    started_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    finished_at TIMESTAMPTZ,
    status TEXT NOT NULL DEFAULT 'running',
    rows_staged INT DEFAULT 0,
    rows_merged INT DEFAULT 0,
    rows_rejected INT DEFAULT 0,
    message TEXT
);

-- KPI presentation view
CREATE OR REPLACE VIEW kpi_project_health AS
SELECT
    p.project_code,
    p.name,
    p.customer_name,
    p.status,
    p.planned_progress_pct,
    p.actual_progress_pct,
    p.budget_total,
    COALESCE(SUM(ac.amount), 0) AS actual_cost_to_date,
    ROUND((p.budget_total * p.actual_progress_pct)::numeric, 2) AS earned_value,
    CASE WHEN p.actual_progress_pct > 0
        THEN ROUND((p.planned_progress_pct / p.actual_progress_pct)::numeric, 2)
        ELSE NULL END AS spi,
    CASE WHEN COALESCE(SUM(ac.amount), 0) > 0
        THEN ROUND(((p.budget_total * p.actual_progress_pct) / SUM(ac.amount))::numeric, 2)
        ELSE NULL END AS cpi,
    CASE WHEN p.budget_total > 0
        THEN ROUND(((COALESCE(SUM(ac.amount), 0) - p.budget_total) / p.budget_total * 100)::numeric, 1)
        ELSE 0 END AS budget_variance_pct
FROM projects p
LEFT JOIN actual_costs ac ON ac.project_id = p.id
GROUP BY p.id;

CREATE OR REPLACE VIEW kpi_utilization AS
SELECT
    e.role,
    DATE_TRUNC('month', te.week_start)::date AS month,
    ROUND(SUM(CASE WHEN te.billable THEN te.hours ELSE 0 END) / 160 * 100, 1) AS utilization_pct
FROM time_entries te
JOIN employees e ON e.id = te.employee_id
GROUP BY e.role, DATE_TRUNC('month', te.week_start);
