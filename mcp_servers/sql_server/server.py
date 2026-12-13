
import json
import os

from mcp.server.fastmcp import FastMCP
from sqlalchemy import text

from database.connection import get_engine
from database.schema_discovery import (
    get_tables,
    get_columns,
    get_relationships,
    get_primary_keys,
)
from security.sql_validator import validate_sql


mcp = FastMCP("SQL Database Analyst")


# ==================================================
# 1. READ-ONLY SQL QUERY EXECUTION
# ==================================================

def execute_readonly_query(query: str) -> dict:
    """
    Validate and execute read-only SQL queries.
    Limits returned rows and applies a SQL Server lock timeout.
    """

    valid, message = validate_sql(query)

    if not valid:
        return {
            "success": False,
            "error": message
        }

    max_rows = int(os.getenv("MAX_QUERY_ROWS", "500"))

    try:
        engine = get_engine()

        with engine.connect() as connection:

            connection.execute(
                text("SET LOCK_TIMEOUT 10000")
            )

            result = connection.execute(text(query))

            columns = list(result.keys())

            rows = result.fetchmany(max_rows + 1)

            truncated = len(rows) > max_rows

            rows = rows[:max_rows]

            formatted_rows = []

            for row in rows:
                formatted_row = {}

                for key, value in row._mapping.items():

                    if hasattr(value, "isoformat"):
                        value = value.isoformat()

                    formatted_row[key] = value

                formatted_rows.append(formatted_row)

            return {
                "success": True,
                "columns": columns,
                "rows": formatted_rows,
                "row_count": len(formatted_rows),
                "truncated": truncated
            }

    except Exception as exc:
        return {
            "success": False,
            "error": str(exc)
        }


# ==================================================
# 2. LIST DATABASE TABLES
# ==================================================

@mcp.tool()
def list_tables() -> str:
    """
    List all user tables in the connected SQL Server database.
    """

    try:
        tables = get_tables()

        return json.dumps({
            "success": True,
            "total_tables": len(tables),
            "tables": tables
        }, default=str)

    except Exception as exc:
        return json.dumps({
            "success": False,
            "error": str(exc)
        })


# ==================================================
# 3. DESCRIBE TABLE
# ==================================================

@mcp.tool()
def describe_table(
    table_schema: str,
    table_name: str
) -> str:
    """
    Describe columns and data types of a database table.
    """

    try:
        columns = get_columns(
            table_schema,
            table_name
        )

        if not columns:
            return json.dumps({
                "success": False,
                "error": "Table not found or has no visible columns."
            })

        return json.dumps({
            "success": True,
            "schema": table_schema,
            "table": table_name,
            "total_columns": len(columns),
            "columns": columns
        }, default=str)

    except Exception as exc:
        return json.dumps({
            "success": False,
            "error": str(exc)
        })


# ==================================================
# 4. DISCOVER TABLE RELATIONSHIPS
# ==================================================

@mcp.tool()
def get_table_relationships() -> str:
    """
    Discover foreign-key relationships between database tables.
    """

    try:
        relationships = get_relationships()

        return json.dumps({
            "success": True,
            "total_relationships": len(relationships),
            "relationships": relationships
        }, default=str)

    except Exception as exc:
        return json.dumps({
            "success": False,
            "error": str(exc)
        })


# ==================================================
# 5. DISCOVER PRIMARY KEYS
# ==================================================

@mcp.tool()
def get_table_primary_keys() -> str:
    """
    Find primary keys for all database tables.
    """

    try:
        primary_keys = get_primary_keys()

        return json.dumps({
            "success": True,
            "total_primary_keys": len(primary_keys),
            "primary_keys": primary_keys
        }, default=str)

    except Exception as exc:
        return json.dumps({
            "success": False,
            "error": str(exc)
        })


# ==================================================
# 6. COMPLETE DATABASE INTELLIGENCE
# ==================================================

@mcp.tool()
def get_database_intelligence() -> str:
    """
    Build a complete database metadata catalog containing:
    - Actual SQL Server database name
    - Tables and schemas
    - Columns and data types
    - Primary keys
    - Foreign-key relationships
    """

    try:
        engine = get_engine()

        # Retrieve actual database name from SQL Server
        with engine.connect() as connection:
            database_name = connection.execute(
                text("SELECT DB_NAME()")
            ).scalar()

        if not database_name:
            raise RuntimeError(
                "Could not determine the current SQL Server database."
            )

        # Discover database metadata
        tables = get_tables()

        primary_keys = get_primary_keys()

        relationships = get_relationships()

        table_metadata = []

        for table in tables:

            schema = table["table_schema"]
            name = table["table_name"]

            columns = get_columns(schema, name)

            table_metadata.append({
                "schema": schema,
                "table": name,
                "full_name": f"{schema}.{name}",
                "total_columns": len(columns),
                "columns": columns
            })

        total_columns = sum(
            item["total_columns"]
            for item in table_metadata
        )

        intelligence = {
            "success": True,
            "database": database_name,
            "total_tables": len(tables),
            "total_columns": total_columns,
            "tables": table_metadata,
            "primary_keys": primary_keys,
            "total_primary_keys": len(primary_keys),
            "relationships": relationships,
            "total_relationships": len(relationships)
        }

        return json.dumps(
            intelligence,
            default=str
        )

    except Exception as exc:

        return json.dumps({
            "success": False,
            "error": str(exc)
        })


# ==================================================
# 7. EXECUTE VALIDATED SQL
# ==================================================

@mcp.tool()
def execute_sql(query: str) -> str:
    """
    Execute a validated, read-only SQL SELECT query.
    """

    result = execute_readonly_query(query)

    return json.dumps(
        result,
        default=str
    )


# ==================================================
# 8. START MCP SERVER
# ==================================================

if __name__ == "__main__":

    mcp.run(
        transport="stdio"
    )
