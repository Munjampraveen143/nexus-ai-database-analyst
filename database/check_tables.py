
import os
import pyodbc
from dotenv import load_dotenv

load_dotenv()

server = os.getenv("DB_SERVER", "localhost")
driver = os.getenv("DB_DRIVER", "ODBC Driver 18 for SQL Server")

connection = pyodbc.connect(
    f"DRIVER={{{driver}}};"
    f"SERVER={server};"
    "DATABASE=AIAnalystDB;"
    "Trusted_Connection=yes;"
    "TrustServerCertificate=yes;"
)

cursor = connection.cursor()

print("Connected database:", cursor.execute(
    "SELECT DB_NAME()"
).fetchone()[0])

cursor.execute("""
    SELECT TABLE_SCHEMA, TABLE_NAME
    FROM INFORMATION_SCHEMA.TABLES
    WHERE TABLE_TYPE = 'BASE TABLE'
    ORDER BY TABLE_NAME
""")

print("\nExisting tables:")

for row in cursor.fetchall():
    print(f"{row.TABLE_SCHEMA}.{row.TABLE_NAME}")

cursor.close()
connection.close()
