
import os
from urllib.parse import quote_plus

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

load_dotenv()


def get_database_url() -> str:
    server = os.getenv("DB_SERVER", "localhost")
    port = os.getenv("DB_PORT", "1433")
    database = os.getenv("DB_NAME", "AIAnalystDB")
    driver = os.getenv(
        "DB_DRIVER", "ODBC Driver 18 for SQL Server"
    )

    trusted = os.getenv(
        "DB_TRUSTED_CONNECTION", "yes"
    ).lower() == "yes"

    encrypt = os.getenv("DB_ENCRYPT", "no")
    trust_certificate = os.getenv(
        "DB_TRUST_SERVER_CERTIFICATE", "yes"
    )

    params = [
        f"DRIVER={{{driver}}}",
        f"SERVER={server},{port}",
        f"DATABASE={database}",
        f"Encrypt={encrypt}",
        f"TrustServerCertificate={trust_certificate}",
    ]

    if trusted:
        params.append("Trusted_Connection=yes")
    else:
        username = os.getenv("DB_USERNAME", "")
        password = os.getenv("DB_PASSWORD", "")

        if not username or not password:
            raise ValueError(
                "Database username and password are required."
            )

        params.extend([
            f"UID={username}",
            f"PWD={password}",
        ])

    connection_string = ";".join(params)

    return (
        "mssql+pyodbc:///?odbc_connect="
        + quote_plus(connection_string)
    )


def get_engine() -> Engine:
    return create_engine(
        get_database_url(),
        pool_pre_ping=True,
        pool_recycle=1800,
        connect_args={
            "timeout": int(
                os.getenv("QUERY_TIMEOUT_SECONDS", "30")
            )
        },
    )


def test_connection() -> dict:
    engine = get_engine()

    with engine.connect() as connection:
        result = connection.execute(
            text("SELECT @@SERVERNAME AS server_name, "
                 "DB_NAME() AS database_name")
        )

        row = result.mappings().first()

        return dict(row) if row else {}
