"""PostgreSQL-backed MCP (Model Context Protocol) server using MCPServer (mcp 2.x) over stdio.

Run standalone to verify:
    python -m app.mcp_server
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
import httpx
from mcp.server.mcpserver import MCPServer
import psycopg
from psycopg.rows import dict_row

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")

mcp = MCPServer("hr-it-helpdesk-postgres")


def _get_conn() -> psycopg.Connection:
    db_url = os.getenv("DATABASE_URL", "postgresql://helpdesk:helpdesk@localhost:5432/helpdesk")
    return psycopg.connect(db_url, row_factory=dict_row)


def _normalize_emp_id(employee_id: str) -> str:
    return employee_id.strip().upper()


@mcp.tool()
def get_employee_leave_balance(employee_id: str) -> str:
    """Look up an employee's remaining annual, sick, personal, and carryover leave days in Postgres.

    Args:
        employee_id: Employee ID such as 'E102'.
    """
    eid = _normalize_emp_id(employee_id)
    with _get_conn() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT e.employee_id, e.full_name, e.department, e.employment_type,
                   l.annual_total, l.annual_used, l.carryover_days,
                   l.sick_total, l.sick_used,
                   l.personal_total, l.personal_used,
                   l.updated_at
            FROM employees e
            JOIN leave_balances l ON l.employee_id = e.employee_id
            WHERE e.employee_id = %s
            """,
            (eid,),
        )
        row = cur.fetchone()

    if not row:
        return json.dumps({"found": False, "message": f"No leave record found for employee ID '{eid}'."})

    annual_remaining = float(row["annual_total"]) + float(row["carryover_days"]) - float(row["annual_used"])
    sick_remaining = float(row["sick_total"]) - float(row["sick_used"])
    personal_remaining = float(row["personal_total"]) - float(row["personal_used"])

    return json.dumps(
        {
            "found": True,
            "employee_id": row["employee_id"],
            "full_name": row["full_name"],
            "department": row["department"],
            "employment_type": row["employment_type"],
            "annual_leave": {
                "total": float(row["annual_total"]),
                "carryover_days": float(row["carryover_days"]),
                "used": float(row["annual_used"]),
                "remaining": round(annual_remaining, 1),
            },
            "sick_leave": {
                "total": float(row["sick_total"]),
                "used": float(row["sick_used"]),
                "remaining": round(sick_remaining, 1),
            },
            "personal_days": {
                "total": float(row["personal_total"]),
                "used": float(row["personal_used"]),
                "remaining": round(personal_remaining, 1),
            },
            "total_remaining_all_types": round(annual_remaining + sick_remaining + personal_remaining, 1),
            "updated_at": str(row["updated_at"]),
        },
        default=str,
    )


@mcp.tool()
def get_employee_profile(employee_id: str) -> str:
    """Fetch an employee's profile details from Postgres by employee ID (e.g., 'E102').

    Note: The helpdesk output guardrail automatically redacts sensitive PII fields
    (email, phone, home address, salary, SSN) before returning to the user.
    """
    eid = _normalize_emp_id(employee_id)
    with _get_conn() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT employee_id, full_name, department, role, manager_id,
                   work_location, start_date, employment_type,
                   email, phone, home_address, annual_salary, ssn_last4
            FROM employees
            WHERE employee_id = %s
            """,
            (eid,),
        )
        row = cur.fetchone()

    if not row:
        return json.dumps({"found": False, "message": f"No employee found with ID '{eid}'."})

    return json.dumps({"found": True, "employee": row}, default=str)


@mcp.tool()
def get_employee_assets(employee_id: str) -> str:
    """List IT hardware assets (laptops, monitors, warranty status) assigned to an employee ID."""
    eid = _normalize_emp_id(employee_id)
    with _get_conn() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT asset_id, asset_type, model, serial_number, assigned_date, warranty_until, status
            FROM it_assets
            WHERE employee_id = %s
            ORDER BY asset_id
            """,
            (eid,),
        )
        rows = cur.fetchall()

    if not rows:
        return json.dumps({"found": False, "employee_id": eid, "assets": [], "message": f"No IT assets found for '{eid}'."})

    return json.dumps({"found": True, "employee_id": eid, "assets": rows}, default=str)


@mcp.tool()
def get_employee_tickets(employee_id: str) -> str:
    """Retrieve open and past HR/IT support tickets for a given employee ID."""
    eid = _normalize_emp_id(employee_id)
    with _get_conn() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT ticket_id, category, priority, title, description, status, external_ref, created_at
            FROM tickets
            WHERE employee_id = %s
            ORDER BY created_at DESC
            """,
            (eid,),
        )
        rows = cur.fetchall()

    return json.dumps({"employee_id": eid, "count": len(rows), "tickets": rows}, default=str)


@mcp.tool()
def list_departments_summary() -> str:
    """Return aggregate headcount per department and work location (no personal data)."""
    with _get_conn() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT department, COUNT(*) AS headcount
            FROM employees
            GROUP BY department
            ORDER BY department
            """
        )
        by_dept = cur.fetchall()
        cur.execute(
            """
            SELECT work_location, COUNT(*) AS headcount
            FROM employees
            GROUP BY work_location
            ORDER BY work_location
            """
        )
        by_loc = cur.fetchall()

    return json.dumps({"by_department": by_dept, "by_location": by_loc}, default=str)


def _create_monday_item_if_configured(title: str, category: str, priority: str, description: str) -> str | None:
    """Optionally mirror the ticket to Monday.com when API credentials are configured."""
    api_key = os.getenv("MONDAY_API_KEY", "").strip()
    board_id = os.getenv("MONDAY_BOARD_ID", "").strip()
    if not api_key or not board_id:
        return None

    item_name = f"[{category}][{priority}] {title}"
    mutation = """
    mutation ($board_id: ID!, $item_name: String!) {
      create_item(board_id: $board_id, item_name: $item_name) {
        id
      }
    }
    """
    try:
        res = httpx.post(
            "https://api.monday.com/v2",
            headers={"Authorization": api_key, "Content-Type": "application/json"},
            json={"query": mutation, "variables": {"board_id": board_id, "item_name": item_name}},
            timeout=10.0,
        )
        res.raise_for_status()
        data: Any = res.json()
        item_id = data.get("data", {}).get("create_item", {}).get("id")
        return f"monday:{item_id}" if item_id else None
    except Exception:
        return None


@mcp.tool()
def create_ticket(
    title: str,
    description: str,
    category: str = "IT",
    priority: str = "Medium",
    employee_id: str | None = None,
) -> str:
    """Create a new HR or IT support ticket in Postgres (and optionally sync to Monday.com).

    Args:
        title: Concise summary of the issue or request.
        description: Full details of the issue or request.
        category: Must be 'HR' or 'IT'.
        priority: Must be 'Low', 'Medium', 'High', or 'Critical'.
        employee_id: Optional employee ID (e.g., 'E102').
    """
    clean_cat = category.strip().upper()
    if clean_cat not in {"HR", "IT"}:
        clean_cat = "IT"

    clean_prio = priority.strip().title()
    if clean_prio not in {"Low", "Medium", "High", "Critical"}:
        clean_prio = "Medium"

    clean_eid = _normalize_emp_id(employee_id) if employee_id else None
    external_ref = _create_monday_item_if_configured(title.strip(), clean_cat, clean_prio, description.strip())

    with _get_conn() as conn, conn.cursor() as cur:
        cur.execute("SELECT nextval('ticket_seq') AS seq_num")
        seq_num = cur.fetchone()["seq_num"]
        ticket_id = f"TKT-{seq_num}"

        cur.execute(
            """
            INSERT INTO tickets (ticket_id, employee_id, category, priority, title, description, status, external_ref)
            VALUES (%s, %s, %s, %s, %s, %s, 'Open', %s)
            RETURNING ticket_id, employee_id, category, priority, title, status, external_ref, created_at
            """,
            (ticket_id, clean_eid, clean_cat, clean_prio, title.strip()[:160], description.strip(), external_ref),
        )
        row = cur.fetchone()
        conn.commit()

    return json.dumps(
        {
            "created": True,
            "backend": "monday.com + postgres" if external_ref else "postgres (mock ticket)",
            "ticket": row,
        },
        default=str,
    )


if __name__ == "__main__":
    mcp.run(transport="stdio")
