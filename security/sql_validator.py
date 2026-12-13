
import re


BLOCKED_KEYWORDS = {
    "INSERT",
    "UPDATE",
    "DELETE",
    "DROP",
    "ALTER",
    "CREATE",
    "TRUNCATE",
    "MERGE",
    "EXEC",
    "EXECUTE",
    "GRANT",
    "REVOKE",
    "DENY",
    "BACKUP",
    "RESTORE",
    "DBCC",
    "USE",
    "SHUTDOWN",
    "WAITFOR",
    "OPENROWSET",
    "OPENDATASOURCE",
    "BULK",
}

BLOCKED_PATTERNS = [
    r"\bxp_[a-zA-Z0-9_]*\b",
    r"\bsp_[a-zA-Z0-9_]*\b",
    r"\bINTO\b",
    r"\bNEXTVAL\b",
    r"\bNEXT\s+VALUE\b",
]


def validate_sql(query: str) -> tuple[bool, str]:
    if not query or not query.strip():
        return False, "SQL query cannot be empty."

    sql = query.strip()

    # Prevent multiple SQL statements.
    if ";" in sql:
        return False, "Multiple statements are not allowed."

    # Prevent SQL comments in generated queries.
    if "--" in sql or "/*" in sql or "*/" in sql:
        return False, "SQL comments are not allowed."

    # Only SELECT or WITH queries are permitted.
    if not re.match(
        r"^(SELECT|WITH)\b",
        sql,
        re.IGNORECASE
    ):
        return False, "Only SELECT queries are permitted."

    # Block dangerous keywords.
    tokens = re.findall(
        r"\b[A-Za-z_][A-Za-z0-9_]*\b",
        sql.upper()
    )

    for token in tokens:
        if token in BLOCKED_KEYWORDS:
            return False, f"Blocked SQL keyword: {token}"

    for pattern in BLOCKED_PATTERNS:
        if re.search(pattern, sql, re.IGNORECASE):
            return False, "Unsafe SQL pattern detected."

    # Reject suspicious SQL constructs.
    if re.search(r"\bINFORMATION_SCHEMA\b", sql, re.I):
        return False, (
            "Use the database schema discovery tools "
            "for metadata access."
        )

    return True, "SQL query passed basic validation."
