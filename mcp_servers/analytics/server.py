import json

from mcp.server.fastmcp import FastMCP
from sqlalchemy import inspect, text
from sqlalchemy.sql.sqltypes import (
    Integer, Numeric, Float, DECIMAL, REAL,
    String, Unicode, CHAR, NCHAR, VARCHAR, NVARCHAR,
    Date, DateTime
)

from database.connection import get_engine
from database.schema_discovery import get_tables


mcp = FastMCP("Database Analytics")


# ============================================================
# COMMON HELPERS
# ============================================================

def get_validated_table(table_schema: str, table_name: str):
    """Validate a table against discovered SQL Server metadata."""

    available = get_tables()

    exists = any(
        item["table_schema"] == table_schema
        and item["table_name"] == table_name
        for item in available
    )

    if not exists:
        raise ValueError(
            f"Table {table_schema}.{table_name} does not exist."
        )

    engine = get_engine()

    columns = inspect(engine).get_columns(
        table_name,
        schema=table_schema
    )

    if not columns:
        raise ValueError("No columns found.")

    schema = table_schema.replace("]", "]]")
    table = table_name.replace("]", "]]")

    qualified_table = f"[{schema}].[{table}]"

    return engine, columns, qualified_table


def quote_column(column_name: str) -> str:
    """Safely quote a SQL Server column identifier."""
    return "[" + column_name.replace("]", "]]") + "]"


def table_label(table_schema: str, table_name: str) -> str:
    return f"{table_schema}.{table_name}"


def is_string_type(column_type) -> bool:
    return isinstance(
        column_type,
        (String, Unicode, CHAR, NCHAR, VARCHAR, NVARCHAR)
    )


def is_numeric_type(column_type) -> bool:
    return isinstance(
        column_type,
        (Integer, Numeric, Float, DECIMAL, REAL)
    )


def is_date_type(column_type) -> bool:
    return isinstance(column_type, (Date, DateTime))


def make_response(data: dict) -> str:
    return json.dumps(data, default=str)


# ============================================================
# 1. EXISTING TOOL: TABLE PROFILE
# ============================================================

@mcp.tool()
def profile_table(table_schema: str, table_name: str) -> str:
    """Generate a full-table profile using SQL Server aggregations."""

    try:
        engine, columns, table = get_validated_table(
            table_schema, table_name
        )

        expressions = ["COUNT_BIG(*) AS [total_rows]"]

        for index, column in enumerate(columns):
            quoted = quote_column(column["name"])

            expressions.extend([
                f"COUNT_BIG(DISTINCT {quoted}) AS [unique_{index}]",
                (
                    f"SUM(CASE WHEN {quoted} IS NULL "
                    f"THEN CONVERT(bigint, 1) "
                    f"ELSE CONVERT(bigint, 0) END) "
                    f"AS [missing_{index}]"
                )
            ])

        query = text(
            f"SELECT {', '.join(expressions)} FROM {table}"
        )

        with engine.connect() as conn:
            row = conn.execute(query).mappings().one()

        total_rows = int(row["total_rows"])
        results = []

        for index, column in enumerate(columns):
            missing = int(row[f"missing_{index}"] or 0)

            results.append({
                "name": column["name"],
                "data_type": str(column["type"]),
                "nullable": column["nullable"],
                "unique_values": int(row[f"unique_{index}"] or 0),
                "missing_values": missing,
                "missing_percentage": round(
                    missing / total_rows * 100, 2
                ) if total_rows else 0
            })

        return make_response({
            "success": True,
            "table": table_label(table_schema, table_name),
            "analysis_scope": "complete_table",
            "total_rows": total_rows,
            "column_count": len(columns),
            "columns": results
        })

    except Exception as exc:
        return make_response({"success": False, "error": str(exc)})


# ============================================================
# 2. EXISTING TOOL: MISSING VALUE DETECTION
# ============================================================

@mcp.tool()
def detect_missing_values(
    table_schema: str,
    table_name: str
) -> str:
    """Detect NULL and blank string values across the complete table."""

    try:
        engine, columns, table = get_validated_table(
            table_schema, table_name
        )

        expressions = ["COUNT_BIG(*) AS [total_rows]"]

        for index, column in enumerate(columns):
            quoted = quote_column(column["name"])

            if is_string_type(column["type"]):
                condition = (
                    f"({quoted} IS NULL OR "
                    f"LEN(LTRIM(RTRIM({quoted}))) = 0)"
                )
            else:
                condition = f"{quoted} IS NULL"

            expressions.append(
                f"SUM(CASE WHEN {condition} "
                f"THEN CONVERT(bigint, 1) "
                f"ELSE CONVERT(bigint, 0) END) "
                f"AS [missing_{index}]"
            )

        query = text(
            f"SELECT {', '.join(expressions)} FROM {table}"
        )

        with engine.connect() as conn:
            row = conn.execute(query).mappings().one()

        total_rows = int(row["total_rows"])
        results = []

        for index, column in enumerate(columns):
            missing = int(row[f"missing_{index}"] or 0)

            results.append({
                "column": column["name"],
                "missing_count": missing,
                "missing_percentage": round(
                    missing / total_rows * 100, 2
                ) if total_rows else 0
            })

        return make_response({
            "success": True,
            "table": table_label(table_schema, table_name),
            "analysis_scope": "complete_table",
            "total_rows": total_rows,
            "columns": results
        })

    except Exception as exc:
        return make_response({"success": False, "error": str(exc)})


# ============================================================
# 3. EXISTING TOOL: EXACT DUPLICATE ROWS
# ============================================================

@mcp.tool()
def detect_duplicate_rows(
    table_schema: str,
    table_name: str
) -> str:
    """Detect exact duplicate complete rows across the full table."""

    try:
        engine, columns, table = get_validated_table(
            table_schema, table_name
        )

        unsupported = [
            column["name"]
            for column in columns
            if str(column["type"]).lower().startswith(
                ("text", "ntext", "image", "xml",
                 "geography", "geometry")
            )
        ]

        if unsupported:
            raise ValueError(
                "Duplicate grouping is not supported for these "
                f"column types: {unsupported}"
            )

        column_list = ", ".join(
            quote_column(column["name"])
            for column in columns
        )

        query = text(f"""
            WITH DuplicateGroups AS (
                SELECT COUNT_BIG(*) AS group_count
                FROM {table}
                GROUP BY {column_list}
                HAVING COUNT_BIG(*) > 1
            )
            SELECT
                COALESCE(SUM(group_count - 1), 0) AS duplicate_rows,
                COUNT_BIG(*) AS duplicate_groups,
                COALESCE(SUM(group_count), 0)
                    AS rows_in_duplicate_groups
            FROM DuplicateGroups
        """)

        with engine.connect() as conn:
            row = conn.execute(query).mappings().one()

        return make_response({
            "success": True,
            "table": table_label(table_schema, table_name),
            "analysis_scope": "complete_table",
            "duplicate_rows": int(row["duplicate_rows"]),
            "duplicate_groups": int(row["duplicate_groups"]),
            "rows_in_duplicate_groups": int(
                row["rows_in_duplicate_groups"]
            ),
            "duplicate_definition": "Exact duplicate across all columns"
        })

    except Exception as exc:
        return make_response({"success": False, "error": str(exc)})


# ============================================================
# 4. EXISTING TOOL: BASIC DESCRIPTIVE STATISTICS
# ============================================================

@mcp.tool()
def get_descriptive_statistics(
    table_schema: str,
    table_name: str
) -> str:
    """Calculate basic descriptive statistics for numeric columns."""

    try:
        engine, columns, table = get_validated_table(
            table_schema, table_name
        )

        numeric_columns = [
            column for column in columns
            if is_numeric_type(column["type"])
        ]

        if not numeric_columns:
            return make_response({
                "success": True,
                "table": table_label(table_schema, table_name),
                "message": "No numeric columns found.",
                "statistics": {}
            })

        expressions = []

        for index, column in enumerate(numeric_columns):
            quoted = quote_column(column["name"])

            expressions.extend([
                f"COUNT_BIG({quoted}) AS [count_{index}]",
                f"MIN({quoted}) AS [min_{index}]",
                f"MAX({quoted}) AS [max_{index}]",
                (
                    f"AVG(TRY_CONVERT(float, {quoted})) "
                    f"AS [mean_{index}]"
                ),
                (
                    f"STDEV(TRY_CONVERT(float, {quoted})) "
                    f"AS [std_{index}]"
                )
            ])

        query = text(
            f"SELECT {', '.join(expressions)} FROM {table}"
        )

        with engine.connect() as conn:
            row = conn.execute(query).mappings().one()

        statistics = {}

        for index, column in enumerate(numeric_columns):
            statistics[column["name"]] = {
                "count": int(row[f"count_{index}"] or 0),
                "mean": row[f"mean_{index}"],
                "std": row[f"std_{index}"],
                "min": row[f"min_{index}"],
                "max": row[f"max_{index}"]
            }

        return make_response({
            "success": True,
            "table": table_label(table_schema, table_name),
            "analysis_scope": "complete_table",
            "statistics": statistics
        })

    except Exception as exc:
        return make_response({"success": False, "error": str(exc)})


# ============================================================
# 5. NEW TOOL: BUSINESS DUPLICATE DETECTION
# ============================================================

@mcp.tool()
def detect_business_duplicates(
    table_schema: str,
    table_name: str
) -> str:
    """
    Detect repeated business values in string columns.

    Compares values after trimming whitespace and converting to lowercase.
    This is not the same as exact duplicate row detection.
    """

    try:
        engine, columns, table = get_validated_table(
            table_schema, table_name
        )

        string_columns = [
            column for column in columns
            if is_string_type(column["type"])
        ]

        results = []

        with engine.connect() as conn:
            for column in string_columns:
                name = column["name"]
                quoted = quote_column(name)

                normalized = (
                    f"LOWER(LTRIM(RTRIM("
                    f"CAST({quoted} AS nvarchar(4000)))))"
                )

                query = text(f"""
                    WITH DuplicateGroups AS (
                        SELECT
                            {normalized} AS normalized_value,
                            COUNT_BIG(*) AS occurrences
                        FROM {table}
                        WHERE {quoted} IS NOT NULL
                          AND LEN(LTRIM(RTRIM(
                              CAST({quoted} AS nvarchar(4000))
                          ))) > 0
                        GROUP BY {normalized}
                        HAVING COUNT_BIG(*) > 1
                    )
                    SELECT
                        COUNT_BIG(*) AS duplicate_groups,
                        COALESCE(SUM(occurrences - 1), 0)
                            AS duplicate_records
                    FROM DuplicateGroups
                """)

                summary = conn.execute(query).mappings().one()

                sample_query = text(f"""
                    SELECT TOP 20
                        {normalized} AS normalized_value,
                        COUNT_BIG(*) AS occurrences
                    FROM {table}
                    WHERE {quoted} IS NOT NULL
                      AND LEN(LTRIM(RTRIM(
                          CAST({quoted} AS nvarchar(4000))
                      ))) > 0
                    GROUP BY {normalized}
                    HAVING COUNT_BIG(*) > 1
                    ORDER BY COUNT_BIG(*) DESC
                """)

                samples = conn.execute(
                    sample_query
                ).mappings().all()

                results.append({
                    "column": name,
                    "duplicate_groups": int(
                        summary["duplicate_groups"]
                    ),
                    "duplicate_records": int(
                        summary["duplicate_records"]
                    ),
                    "examples": [
                        {
                            "normalized_value": item["normalized_value"],
                            "occurrences": int(item["occurrences"])
                        }
                        for item in samples
                    ]
                })

        return make_response({
            "success": True,
            "table": table_label(table_schema, table_name),
            "definition": (
                "Repeated non-empty string values after trimming "
                "whitespace and converting to lowercase."
            ),
            "columns_analyzed": len(string_columns),
            "results": results
        })

    except Exception as exc:
        return make_response({"success": False, "error": str(exc)})


# ============================================================
# 6. NEW TOOL: CATEGORICAL ANALYSIS
# ============================================================

@mcp.tool()
def analyze_categorical_columns(
    table_schema: str,
    table_name: str
) -> str:
    """
    Analyze categorical string columns.

    Returns distinct counts and the 20 most frequent values per column.
    """

    try:
        engine, columns, table = get_validated_table(
            table_schema, table_name
        )

        string_columns = [
            column for column in columns
            if is_string_type(column["type"])
        ]

        results = []

        with engine.connect() as conn:
            for column in string_columns:
                name = column["name"]
                quoted = quote_column(name)

                query = text(f"""
                    SELECT
                        COUNT_BIG(DISTINCT
                            CAST({quoted} AS nvarchar(4000))
                        ) AS distinct_values,
                        COUNT_BIG(*) AS total_non_null
                    FROM {table}
                    WHERE {quoted} IS NOT NULL
                """)

                summary = conn.execute(query).mappings().one()

                frequency_query = text(f"""
                    SELECT TOP 20
                        CAST({quoted} AS nvarchar(4000)) AS category,
                        COUNT_BIG(*) AS frequency
                    FROM {table}
                    WHERE {quoted} IS NOT NULL
                    GROUP BY CAST({quoted} AS nvarchar(4000))
                    ORDER BY COUNT_BIG(*) DESC
                """)

                frequencies = conn.execute(
                    frequency_query
                ).mappings().all()

                results.append({
                    "column": name,
                    "distinct_values": int(
                        summary["distinct_values"] or 0
                    ),
                    "total_non_null": int(
                        summary["total_non_null"] or 0
                    ),
                    "top_categories": [
                        {
                            "category": item["category"],
                            "frequency": int(item["frequency"])
                        }
                        for item in frequencies
                    ]
                })

        return make_response({
            "success": True,
            "table": table_label(table_schema, table_name),
            "analysis_scope": "complete_table",
            "columns_analyzed": len(string_columns),
            "results": results
        })

    except Exception as exc:
        return make_response({"success": False, "error": str(exc)})


# ============================================================
# 7. NEW TOOL: ADVANCED NUMERIC PROFILING
# ============================================================

@mcp.tool()
def analyze_numeric_columns(
    table_schema: str,
    table_name: str
) -> str:
    """
    Calculate numeric statistics, median, quartiles and IQR outliers.

    Outliers are defined using:
    Lower fence = Q1 - 1.5 * IQR
    Upper fence = Q3 + 1.5 * IQR
    """

    try:
        engine, columns, table = get_validated_table(
            table_schema, table_name
        )

        numeric_columns = [
            column for column in columns
            if is_numeric_type(column["type"])
        ]

        results = {}

        with engine.connect() as conn:
            for column in numeric_columns:
                name = column["name"]
                quoted = quote_column(name)

                query = text(f"""
                    WITH NumericValues AS (
                        SELECT TRY_CONVERT(float, {quoted}) AS value
                        FROM {table}
                        WHERE {quoted} IS NOT NULL
                    ),
                    Percentiles AS (
                        SELECT
                            value,
                            PERCENTILE_CONT(0.25)
                                WITHIN GROUP (ORDER BY value)
                                OVER () AS q1,
                            PERCENTILE_CONT(0.50)
                                WITHIN GROUP (ORDER BY value)
                                OVER () AS median,
                            PERCENTILE_CONT(0.75)
                                WITHIN GROUP (ORDER BY value)
                                OVER () AS q3
                        FROM NumericValues
                        WHERE value IS NOT NULL
                    ),
                    Summary AS (
                        SELECT
                            COUNT_BIG(value) AS value_count,
                            AVG(value) AS mean_value,
                            STDEV(value) AS std_value,
                            MIN(value) AS min_value,
                            MAX(value) AS max_value
                        FROM NumericValues
                    )
                    SELECT
                        s.value_count,
                        s.mean_value,
                        s.std_value,
                        s.min_value,
                        s.max_value,
                        MAX(p.q1) AS q1,
                        MAX(p.median) AS median,
                        MAX(p.q3) AS q3
                    FROM Summary s
                    LEFT JOIN Percentiles p ON 1 = 1
                    GROUP BY
                        s.value_count,
                        s.mean_value,
                        s.std_value,
                        s.min_value,
                        s.max_value
                """)

                row = conn.execute(query).mappings().one()

                q1 = row["q1"]
                median = row["median"]
                q3 = row["q3"]

                outlier_count = 0
                lower_fence = None
                upper_fence = None
                iqr = None

                if q1 is not None and q3 is not None:
                    iqr = float(q3) - float(q1)
                    lower_fence = float(q1) - 1.5 * iqr
                    upper_fence = float(q3) + 1.5 * iqr

                    outlier_query = text(f"""
                        SELECT COUNT_BIG(*) AS outlier_count
                        FROM {table}
                        WHERE TRY_CONVERT(float, {quoted}) < :lower_fence
                           OR TRY_CONVERT(float, {quoted}) > :upper_fence
                    """)

                    outlier_row = conn.execute(
                        outlier_query,
                        {
                            "lower_fence": lower_fence,
                            "upper_fence": upper_fence
                        }
                    ).mappings().one()

                    outlier_count = int(
                        outlier_row["outlier_count"] or 0
                    )

                results[name] = {
                    "count": int(row["value_count"] or 0),
                    "mean": row["mean_value"],
                    "median": median,
                    "standard_deviation": row["std_value"],
                    "minimum": row["min_value"],
                    "maximum": row["max_value"],
                    "q1": q1,
                    "q3": q3,
                    "iqr": iqr,
                    "lower_outlier_fence": lower_fence,
                    "upper_outlier_fence": upper_fence,
                    "outlier_count": outlier_count
                }

        return make_response({
            "success": True,
            "table": table_label(table_schema, table_name),
            "outlier_method": "1.5 * IQR",
            "statistics": results
        })

    except Exception as exc:
        return make_response({"success": False, "error": str(exc)})


# ============================================================
# 8. NEW TOOL: TEXT QUALITY ANALYSIS
# ============================================================

@mcp.tool()
def analyze_text_quality(
    table_schema: str,
    table_name: str
) -> str:
    """
    Analyze blank values, leading/trailing spaces and case variations
    in string columns.
    """

    try:
        engine, columns, table = get_validated_table(
            table_schema, table_name
        )

        string_columns = [
            column for column in columns
            if is_string_type(column["type"])
        ]

        results = []

        with engine.connect() as conn:
            for column in string_columns:
                name = column["name"]
                quoted = quote_column(name)

                raw_value = (
                    f"CAST({quoted} AS nvarchar(4000))"
                )

                query = text(f"""
                    SELECT
                        COUNT_BIG(*) AS total_rows,

                        SUM(CASE
                            WHEN {quoted} IS NULL
                              OR LEN(LTRIM(RTRIM({raw_value}))) = 0
                            THEN CONVERT(bigint, 1)
                            ELSE CONVERT(bigint, 0)
                        END) AS blank_values,

                        SUM(CASE
                            WHEN {quoted} IS NOT NULL
                             AND (
                                DATALENGTH({raw_value}) <>
                                DATALENGTH(LTRIM(RTRIM({raw_value})))
                             )
                            THEN CONVERT(bigint, 1)
                            ELSE CONVERT(bigint, 0)
                        END) AS whitespace_values,

                        COUNT(DISTINCT
                            {raw_value} COLLATE Latin1_General_100_BIN2
                        ) AS case_sensitive_distinct,

                        COUNT(DISTINCT
                            LOWER(LTRIM(RTRIM({raw_value})))
                        ) AS normalized_distinct

                    FROM {table}
                """)

                row = conn.execute(query).mappings().one()

                raw_distinct = int(
                    row["case_sensitive_distinct"] or 0
                )
                normalized_distinct = int(
                    row["normalized_distinct"] or 0
                )

                results.append({
                    "column": name,
                    "blank_values": int(row["blank_values"] or 0),
                    "leading_or_trailing_whitespace": int(
                        row["whitespace_values"] or 0
                    ),
                    "case_sensitive_distinct_values": raw_distinct,
                    "normalized_distinct_values": normalized_distinct,
                    "possible_case_or_whitespace_variations": max(
                        0, raw_distinct - normalized_distinct
                    )
                })

        return make_response({
            "success": True,
            "table": table_label(table_schema, table_name),
            "columns_analyzed": len(string_columns),
            "results": results
        })

    except Exception as exc:
        return make_response({"success": False, "error": str(exc)})


# ============================================================
# 9. NEW TOOL: DATE PROFILING
# ============================================================

@mcp.tool()
def analyze_date_columns(
    table_schema: str,
    table_name: str
) -> str:
    """Analyze date columns for ranges, NULLs and future dates."""

    try:
        engine, columns, table = get_validated_table(
            table_schema, table_name
        )

        date_columns = [
            column for column in columns
            if is_date_type(column["type"])
        ]

        results = []

        with engine.connect() as conn:
            for column in date_columns:
                name = column["name"]
                quoted = quote_column(name)

                query = text(f"""
                    SELECT
                        COUNT_BIG(*) AS total_rows,
                        COUNT_BIG({quoted}) AS non_null_values,
                        MIN({quoted}) AS earliest_value,
                        MAX({quoted}) AS latest_value,
                        SUM(CASE
                            WHEN {quoted} > GETDATE()
                            THEN CONVERT(bigint, 1)
                            ELSE CONVERT(bigint, 0)
                        END) AS future_values
                    FROM {table}
                """)

                row = conn.execute(query).mappings().one()

                total = int(row["total_rows"] or 0)
                non_null = int(row["non_null_values"] or 0)

                results.append({
                    "column": name,
                    "total_rows": total,
                    "non_null_values": non_null,
                    "missing_values": total - non_null,
                    "earliest_value": row["earliest_value"],
                    "latest_value": row["latest_value"],
                    "future_values": int(row["future_values"] or 0)
                })

        return make_response({
            "success": True,
            "table": table_label(table_schema, table_name),
            "columns_analyzed": len(date_columns),
            "results": results
        })

    except Exception as exc:
        return make_response({"success": False, "error": str(exc)})


# ============================================================
# 10. NEW TOOL: OVERALL DATA QUALITY SCORE
# ============================================================

@mcp.tool()
def calculate_data_quality_score(
    table_schema: str,
    table_name: str
) -> str:
    """
    Calculate a transparent data quality score.

    Completeness = percentage of cells that are not NULL or blank.
    Uniqueness = percentage of rows not counted as exact duplicates.

    Overall score:
        70% completeness + 30% uniqueness

    If exact duplicate analysis is unsupported for the table's
    data types, the score uses completeness only and reports that.
    """

    try:
        engine, columns, table = get_validated_table(
            table_schema, table_name
        )

        expressions = ["COUNT_BIG(*) AS total_rows"]

        for index, column in enumerate(columns):
            quoted = quote_column(column["name"])

            if is_string_type(column["type"]):
                condition = (
                    f"({quoted} IS NULL OR "
                    f"LEN(LTRIM(RTRIM({quoted}))) = 0)"
                )
            else:
                condition = f"{quoted} IS NULL"

            expressions.append(
                f"SUM(CASE WHEN {condition} "
                f"THEN CONVERT(bigint, 1) "
                f"ELSE CONVERT(bigint, 0) END) "
                f"AS missing_{index}"
            )

        profile_query = text(
            f"SELECT {', '.join(expressions)} FROM {table}"
        )

        with engine.connect() as conn:
            row = conn.execute(
                profile_query
            ).mappings().one()

            total_rows = int(row["total_rows"] or 0)
            total_cells = total_rows * len(columns)

            missing_cells = sum(
                int(row[f"missing_{index}"] or 0)
                for index in range(len(columns))
            )

            completeness = (
                (total_cells - missing_cells) / total_cells * 100
                if total_cells else 100.0
            )

            uniqueness = None
            duplicate_rows = None
            score_method = "completeness_only"

            unsupported = [
                column["name"]
                for column in columns
                if str(column["type"]).lower().startswith(
                    ("text", "ntext", "image", "xml",
                     "geography", "geometry")
                )
            ]

            if not unsupported and total_rows:
                column_list = ", ".join(
                    quote_column(column["name"])
                    for column in columns
                )

                duplicate_query = text(f"""
                    WITH DuplicateGroups AS (
                        SELECT COUNT_BIG(*) AS group_count
                        FROM {table}
                        GROUP BY {column_list}
                        HAVING COUNT_BIG(*) > 1
                    )
                    SELECT COALESCE(
                        SUM(group_count - 1), 0
                    ) AS duplicate_rows
                    FROM DuplicateGroups
                """)

                duplicate_result = conn.execute(
                    duplicate_query
                ).mappings().one()

                duplicate_rows = int(
                    duplicate_result["duplicate_rows"] or 0
                )

                uniqueness = max(
                    0.0,
                    (total_rows - duplicate_rows) / total_rows * 100
                )

                score = completeness * 0.70 + uniqueness * 0.30
                score_method = "70% completeness + 30% uniqueness"

            elif total_rows:
                score = completeness
                score_method = (
                    "Completeness only; exact duplicate analysis "
                    f"unsupported for columns: {unsupported}"
                )

            else:
                score = 100.0
                completeness = 100.0
                score_method = "Empty table; no cells to evaluate"

        return make_response({
            "success": True,
            "table": table_label(table_schema, table_name),
            "total_rows": total_rows,
            "total_columns": len(columns),
            "total_cells": total_cells,
            "missing_cells": missing_cells,
            "completeness_percentage": round(completeness, 2),
            "uniqueness_percentage": (
                round(uniqueness, 2)
                if uniqueness is not None else None
            ),
            "exact_duplicate_rows": duplicate_rows,
            "data_quality_score": round(score, 2),
            "scoring_method": score_method,
            "score_interpretation": {
                "90_to_100": "Excellent",
                "75_to_89": "Good",
                "50_to_74": "Needs improvement",
                "below_50": "Poor"
            },
            "note": (
                "This is a rule-based indicator, not a universal "
                "industry standard. It measures completeness and "
                "exact-row uniqueness only."
            )
        })

    except Exception as exc:
        return make_response({"success": False, "error": str(exc)})


# ============================================================
# START MCP SERVER
# ============================================================

if __name__ == "__main__":
    mcp.run(transport="stdio")