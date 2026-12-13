
import pyodbc

SERVER = r"localhost"
DATABASE = "master"
DRIVER = "{ODBC Driver 18 for SQL Server}"

connection_string = (
    f"DRIVER={DRIVER};"
    f"SERVER={SERVER};"
    f"DATABASE={DATABASE};"
    "Trusted_Connection=yes;"
    "TrustServerCertificate=yes;"
)

try:
    connection = pyodbc.connect(connection_string, autocommit=True)
    cursor = connection.cursor()

    cursor.execute("""
        IF DB_ID('AIAnalystDB') IS NULL
        BEGIN
            CREATE DATABASE AIAnalystDB;
        END
    """)

    print("AIAnalystDB created successfully!")

    cursor.close()
    connection.close()

except Exception as error:
    print("Database creation failed:", error)
