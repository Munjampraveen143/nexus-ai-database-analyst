
from sqlalchemy import text

from database.connection import get_engine


def get_tables() -> list[dict]:
    query = text("""
        SELECT
            TABLE_SCHEMA AS table_schema,
            TABLE_NAME AS table_name
        FROM INFORMATION_SCHEMA.TABLES
        WHERE TABLE_TYPE = 'BASE TABLE'
        ORDER BY TABLE_SCHEMA, TABLE_NAME
    """)

    with get_engine().connect() as conn:
        rows = conn.execute(query).mappings().all()

    return [dict(row) for row in rows]


def get_columns(table_schema: str, table_name: str) -> list[dict]:
    query = text("""
        SELECT
            COLUMN_NAME AS column_name,
            DATA_TYPE AS data_type,
            IS_NULLABLE AS is_nullable,
            CHARACTER_MAXIMUM_LENGTH AS max_length
        FROM INFORMATION_SCHEMA.COLUMNS
        WHERE TABLE_SCHEMA = :schema
          AND TABLE_NAME = :table
        ORDER BY ORDINAL_POSITION
    """)

    with get_engine().connect() as conn:
        rows = conn.execute(
            query,
            {
                "schema": table_schema,
                "table": table_name
            }
        ).mappings().all()

    return [dict(row) for row in rows]


def get_relationships() -> list[dict]:
    query = text("""
        SELECT
            fk.name AS foreign_key_name,
            SCHEMA_NAME(parent.schema_id) AS parent_schema,
            parent.name AS parent_table,
            parent_col.name AS parent_column,
            SCHEMA_NAME(referenced.schema_id) AS referenced_schema,
            referenced.name AS referenced_table,
            referenced_col.name AS referenced_column
        FROM sys.foreign_keys fk
        INNER JOIN sys.foreign_key_columns fkc
            ON fk.object_id = fkc.constraint_object_id
        INNER JOIN sys.tables parent
            ON fkc.parent_object_id = parent.object_id
        INNER JOIN sys.columns parent_col
            ON fkc.parent_object_id = parent_col.object_id
            AND fkc.parent_column_id = parent_col.column_id
        INNER JOIN sys.tables referenced
            ON fkc.referenced_object_id = referenced.object_id
        INNER JOIN sys.columns referenced_col
            ON fkc.referenced_object_id = referenced_col.object_id
            AND fkc.referenced_column_id = referenced_col.column_id
        ORDER BY parent_table
    """)

    with get_engine().connect() as conn:
        rows = conn.execute(query).mappings().all()

    return [dict(row) for row in rows]


def get_primary_keys() -> list[dict]:
    query = text("""
        SELECT
            SCHEMA_NAME(t.schema_id) AS table_schema,
            t.name AS table_name,
            c.name AS column_name,
            kc.name AS constraint_name
        FROM sys.key_constraints kc
        INNER JOIN sys.tables t
            ON kc.parent_object_id = t.object_id
        INNER JOIN sys.index_columns ic
            ON kc.parent_object_id = ic.object_id
            AND kc.unique_index_id = ic.index_id
        INNER JOIN sys.columns c
            ON ic.object_id = c.object_id
            AND ic.column_id = c.column_id
        WHERE kc.type = 'PK'
        ORDER BY table_name
    """)

    with get_engine().connect() as conn:
        rows = conn.execute(query).mappings().all()

    return [dict(row) for row in rows]
