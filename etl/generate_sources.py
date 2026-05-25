"""Generate messy source exports with intentional duplicates for demo ETL."""

from pathlib import Path

import pandas as pd

from etl.config import SOURCES_DIR

PROJECTS = [
    ("NL-2024-001", "Substation Upgrade", "Acme Energy", "active", "2025-06-30", 450000),
    ("NL-2024-002", "Pipeline Inspection Q2", "BlueRiver Gas", "active", "2025-05-15", 120000),
    ("NL-2024-003", "Solar Farm Commissioning", "Helios Power", "active", "2025-08-01", 890000),
    ("NL-2024-004", "Substation Maintenance", "Acme Energy", "active", "2025-04-30", 75000),
    ("NL-2024-005", "Emergency Valve Repair", "BlueRiver Gas", "closed", "2025-02-28", 42000),
    ("NL-2024-006", "Fiber Trenching Phase 1", "MetroNet", "active", "2025-07-20", 310000),
    ("NL-2024-007", "Fiber Trenching Phase 2", "MetroNet", "planning", "2025-11-01", 280000),
    ("NL-2024-008", "Wind Turbine Gearbox Swap", "Prairie Wind Co", "active", "2025-09-15", 520000),
    ("NL-2024-009", "Cathodic Protection Survey", "Coastal Oil", "active", "2025-05-30", 95000),
    ("NL-2024-010", "Tank Farm Coating", "Coastal Oil", "active", "2025-06-15", 180000),
    ("NL-2024-011", "Switchgear Retrofit", "GridSouth", "active", "2025-07-01", 215000),
    ("NL-2024-012", "Line Clearing Mile 40-60", "GridSouth", "active", "2025-05-20", 88000),
    ("NL-2024-013", "Metering Station Build", "Town of Lakewood", "active", "2025-10-01", 640000),
    ("NL-2024-014", "HVAC Plant Overhaul", "Lakewood Schools", "active", "2025-08-30", 195000),
    ("NL-2024-015", "Boiler Replacement", "Lakewood Schools", "planning", "2025-12-15", 240000),
    ("NL-2024-016", "Warehouse LED Retrofit", "FastFreight", "active", "2025-04-15", 67000),
    ("NL-2024-017", "Dock Crane Inspection", "Harbor Authority", "active", "2025-05-10", 54000),
    ("NL-2024-018", "Water Main Relocation", "City Utilities", "active", "2025-06-01", 410000),
    ("NL-2024-019", "SCADA Integration", "City Utilities", "active", "2025-07-15", 155000),
    ("NL-2024-020", "EV Charger Install — Lot A", "Retail Plaza LLC", "active", "2025-05-25", 92000),
]

# Spreadsheet-only (no PSA row)
SPREADSHEET_ONLY = [
    ("NL-2024-021", "Parking Lot Lighting", "Retail Plaza LLC", "ops tracker only", "2025-06-10", 38000),
    ("NL-2024-022", "Generator Load Bank Test", "Harbor Authority", "weekend job", "2025-04-20", 22000),
]

# Duplicate aliases in spreadsheet (same job, different formatting)
SPREADSHEET_DUPES = [
    ("NL2024001", "Substation Upgrade", "Acme Energy", "duplicate of PSA-001", "2025-06-30", 450000),
    ("NL 2024 002", "Pipeline Inspection", "BlueRiver Gas", "typo row", "2025-05-15", 120000),
    ("nl-2024-016", "Warehouse LED", "FastFreight", "re-entry", "2025-04-15", 67000),
]


def main() -> None:
    SOURCES_DIR.mkdir(parents=True, exist_ok=True)

    psa = pd.DataFrame(
        PROJECTS,
        columns=["job_id", "project_name", "customer", "status", "planned_end", "budget_usd"],
    )
    psa.to_csv(SOURCES_DIR / "psa_projects_export.csv", index=False)

    sheet_rows = []
    for code, name, customer, notes, end, budget in PROJECTS[:8]:
        sheet_rows.append((code.replace("-", ""), name, customer, notes, end, budget))
    for row in SPREADSHEET_DUPES:
        sheet_rows.append(row)
    for row in SPREADSHEET_ONLY:
        sheet_rows.append(row)

    sheet = pd.DataFrame(
        sheet_rows,
        columns=["project_num", "project_title", "client", "pm_notes", "end_date", "budget"],
    )
    sheet.to_csv(SOURCES_DIR / "spreadsheet_projects.csv", index=False)

    cost_rows = []
    categories = ["labor", "materials", "subcontract", "travel"]
    for i, (code, _, _, _, _, budget) in enumerate(PROJECTS):
        burn = float(budget) * (0.35 + (i % 5) * 0.08)
        if burn > budget * 1.15:
            burn = budget * 1.12  # some over budget
        month = "2025-03-01" if i % 2 == 0 else "2025-04-01"
        cc = f"CC-{2000 + (i % 3) * 100}"
        for cat, share in zip(categories, [0.45, 0.3, 0.15, 0.1]):
            cost_rows.append((cc, code, month, cat, round(burn * share, 2)))

    costs = pd.DataFrame(
        cost_rows,
        columns=["cc_code", "project_label", "month", "category", "amount"],
    )
    costs.to_csv(SOURCES_DIR / "accounting_costs_export.csv", index=False)

    print(f"Wrote source exports to {SOURCES_DIR}")


if __name__ == "__main__":
    main()
