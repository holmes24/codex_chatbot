"""Identify the department SQL Server version once authorised read access is configured.  Usage: python -m scripts.inspect_mssql"""
import json
from app.integrations.mssql import inspect_server_version

if __name__ == "__main__":
    print(json.dumps(inspect_server_version(), indent=2, default=str))
