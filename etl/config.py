import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://northline:northline@localhost:5432/northline_ops",
)

SOURCES_DIR = ROOT / "data" / "sources"
REPORTS_DIR = ROOT / "reports"
SCHEMA_PATH = ROOT / "db" / "schema.sql"
SEED_REFERENCE_PATH = ROOT / "db" / "seed_reference.sql"
