
import os
import pyodbc
from dotenv import load_dotenv

load_dotenv()

server = os.getenv("DB_SERVER", "localhost")
driver = os.getenv(
    "DB_DRIVER",
    "ODBC Driver 18 for SQL Server"
)

connection = pyodbc.connect(
    f"DRIVER={{{driver}}};"
    f"SERVER={server};"
    "DATABASE=AIAnalystDB;"
    "Trusted_Connection=yes;"
    "TrustServerCertificate=yes;"
)

cursor = connection.cursor()

cursor.execute("""
    SELECT
        c.CustomerName,
        o.OrderID,
        o.OrderDate,
        o.OrderStatus,
        p.ProductName,
        oi.Quantity,
        oi.UnitPrice,
        oi.Quantity * oi.UnitPrice AS LineRevenue
    FROM dbo.Orders o
    JOIN dbo.Customers c
        ON o.CustomerID = c.CustomerID
    JOIN dbo.OrderItems oi
        ON o.OrderID = oi.OrderID
    JOIN dbo.Products p
        ON oi.ProductID = p.ProductID
    ORDER BY o.OrderID;
""")

for row in cursor.fetchall():
    print(row)

cursor.close()
connection.close()
