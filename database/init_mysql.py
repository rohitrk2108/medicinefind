"""Initialize the MySQL `medicine_finder_db` database from schema.sql and seed.sql."""

from __future__ import annotations

import sys
from pathlib import Path

import mysql.connector

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from config import Config


def _execute_sql_script(cursor, sql_text: str) -> None:
    # Strip full-line SQL comments before splitting statements cleanly
    cleaned_lines = [
        line for line in sql_text.splitlines() if not line.lstrip().startswith("--")
    ]
    cleaned_sql = "\n".join(cleaned_lines)
    for statement in cleaned_sql.split(";"):
        stmt = statement.strip()
        if stmt:
            cursor.execute(stmt)


def main() -> None:
    schema_path = Path(__file__).resolve().parent / "schema.sql"
    seed_path = Path(__file__).resolve().parent / "seed.sql"

    conn = mysql.connector.connect(
        host=Config.DB_HOST,
        port=Config.DB_PORT,
        user=Config.DB_USER,
        password=Config.DB_PASSWORD,
        charset="utf8mb4",
    )
    try:
        cursor = conn.cursor()
        _execute_sql_script(cursor, schema_path.read_text(encoding="utf-8"))
        _execute_sql_script(cursor, seed_path.read_text(encoding="utf-8"))
        conn.commit()

        cursor.execute(f"USE {Config.DB_NAME}")
        tables = [
            "users",
            "pharmacies",
            "medicines",
            "pharmacy_inventory",
            "search_history",
            "pharmacy_approval_logs",
        ]
        print(f"MySQL Server: {conn.server_info}")
        print(f"Initialized database '{Config.DB_NAME}':")
        for tbl in tables:
            cursor.execute(f"SELECT COUNT(*) FROM {tbl}")
            count = cursor.fetchone()[0]
            print(f"  - {tbl}: {count} rows")
        cursor.close()
    finally:
        conn.close()


if __name__ == "__main__":
    main()
