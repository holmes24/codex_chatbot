"""MSSQL integration boundary.

MSSQL is the department's operational source of truth. This project:
  * does NOT migrate, copy or modify it,
  * never lets the LLM build or run SQL,
  * only offers a read-only version inspection once authorised connection details exist.

Citizen data must be reached through the department's authorised APIs and business logic.
If the department later authorises direct read access for specific views, implement a
repository here with fixed, parameterised queries and wire it into a provider.
"""
from __future__ import annotations

from app.core.config import get_settings


def inspect_server_version() -> dict:
    conn_str = get_settings().mssql_odbc_connection_string
    if not conn_str:
        return {"configured": False, "message": "MSSQL_ODBC_CONNECTION_STRING not set; no database access attempted."}
    try:
        import pyodbc  # optional dependency, install only when access is authorised
    except ImportError:
        return {"configured": True, "message": "pyodbc is not installed (pip install pyodbc)."}
    with pyodbc.connect(conn_str, timeout=10, readonly=True) as conn:  # type: ignore[call-arg]
        row = conn.cursor().execute("SELECT @@VERSION, SERVERPROPERTY('ProductVersion'), SERVERPROPERTY('Edition')").fetchone()
    return {"configured": True, "version": row[0], "product_version": str(row[1]), "edition": str(row[2])}
