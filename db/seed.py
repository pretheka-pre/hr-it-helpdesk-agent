"""Idempotent PostgreSQL schema & seed runner.

Useful when running against a fresh cloud Postgres instance (e.g., Neon or Supabase)
where docker-entrypoint-initdb.d does not run automatically.
"""

from pathlib import Path
import os
import sys

from dotenv import load_dotenv
import psycopg


def seed_database() -> None:
    root = Path(__file__).resolve().parent.parent
    load_dotenv(root / ".env")

    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        print("ERROR: DATABASE_URL is not set in .env or environment.", file=sys.stderr)
        sys.exit(1)

    sql_path = Path(__file__).resolve().parent / "init.sql"
    sql = sql_path.read_text(encoding="utf-8")

    with psycopg.connect(database_url, autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
            cur.execute("SELECT COUNT(*) FROM employees")
            emp_count = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM leave_balances")
            leave_count = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM it_assets")
            asset_count = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM tickets")
            ticket_count = cur.fetchone()[0]

    print(
        f"Database seeded successfully: "
        f"{emp_count} employees, {leave_count} leave records, "
        f"{asset_count} IT assets, {ticket_count} tickets."
    )


if __name__ == "__main__":
    seed_database()
