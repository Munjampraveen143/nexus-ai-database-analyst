
import os
import pyodbc
from dotenv import load_dotenv

load_dotenv()

# SQL Server configuration
SERVER = os.getenv("DB_SERVER", "localhost")
DRIVER = os.getenv(
    "DB_DRIVER",
    "ODBC Driver 18 for SQL Server"
)

CONNECTION_STRING = (
    f"DRIVER={{{DRIVER}}};"
    f"SERVER={SERVER};"
    "DATABASE=AIAnalystDB;"
    "Trusted_Connection=yes;"
    "TrustServerCertificate=yes;"
)

# Create tables in dependency order
CREATE_TABLES = [

    # 1. Customers
    """
    IF OBJECT_ID('dbo.Customers', 'U') IS NULL
    BEGIN
        CREATE TABLE dbo.Customers (
            CustomerID INT IDENTITY(1,1) PRIMARY KEY,
            CustomerName NVARCHAR(100) NOT NULL,
            Email NVARCHAR(150) UNIQUE,
            City NVARCHAR(100),
            Country NVARCHAR(100),
            CreatedAt DATETIME2 DEFAULT SYSDATETIME()
        );
    END;
    """,

    # 2. Products
    """
    IF OBJECT_ID('dbo.Products', 'U') IS NULL
    BEGIN
        CREATE TABLE dbo.Products (
            ProductID INT IDENTITY(1,1) PRIMARY KEY,
            ProductName NVARCHAR(150) NOT NULL,
            Category NVARCHAR(100),
            UnitPrice DECIMAL(12,2) NOT NULL
                CHECK (UnitPrice >= 0),
            StockQuantity INT NOT NULL DEFAULT 0
                CHECK (StockQuantity >= 0)
        );
    END;
    """,

    # 3. Orders
    """
    IF OBJECT_ID('dbo.Orders', 'U') IS NULL
    BEGIN
        CREATE TABLE dbo.Orders (
            OrderID INT IDENTITY(1,1) PRIMARY KEY,
            CustomerID INT NOT NULL,
            OrderDate DATE NOT NULL,
            OrderStatus NVARCHAR(30) NOT NULL,

            CONSTRAINT FK_Orders_Customers
                FOREIGN KEY (CustomerID)
                REFERENCES dbo.Customers(CustomerID)
        );
    END;
    """,

    # 4. OrderItems
    """
    IF OBJECT_ID('dbo.OrderItems', 'U') IS NULL
    BEGIN
        CREATE TABLE dbo.OrderItems (
            OrderItemID INT IDENTITY(1,1) PRIMARY KEY,
            OrderID INT NOT NULL,
            ProductID INT NOT NULL,
            Quantity INT NOT NULL CHECK (Quantity > 0),
            UnitPrice DECIMAL(12,2) NOT NULL
                CHECK (UnitPrice >= 0),

            CONSTRAINT FK_OrderItems_Orders
                FOREIGN KEY (OrderID)
                REFERENCES dbo.Orders(OrderID),

            CONSTRAINT FK_OrderItems_Products
                FOREIGN KEY (ProductID)
                REFERENCES dbo.Products(ProductID)
        );
    END;
    """
]


# Sample customer data
CUSTOMERS = [
    ("Arun Kumar", "arun@example.com", "Hyderabad", "India"),
    ("Priya Sharma", "priya@example.com", "Mumbai", "India"),
    ("Rahul Verma", "rahul@example.com", "Delhi", "India"),
    ("Sneha Reddy", "sneha@example.com", "Bengaluru", "India"),
    ("John Smith", "john@example.com", "London", "UK"),
    ("David Wilson", "david@example.com", "New York", "USA"),
    ("Emma Brown", "emma@example.com", "Sydney", "Australia"),
    ("Kiran Rao", "kiran@example.com", "Pune", "India"),
    ("Ananya Das", "ananya@example.com", "Kolkata", "India"),
    ("Michael Lee", "michael@example.com", "Toronto", "Canada")
]


# Sample product data
PRODUCTS = [
    ("Laptop", "Electronics", 65000, 25),
    ("Smartphone", "Electronics", 30000, 50),
    ("Headphones", "Accessories", 2500, 100),
    ("Keyboard", "Accessories", 1500, 75),
    ("Monitor", "Electronics", 18000, 30),
    ("Office Chair", "Furniture", 8500, 20),
    ("Desk", "Furniture", 12000, 15),
    ("Mouse", "Accessories", 800, 150)
]


# Sample orders
ORDERS = [
    (1, "2026-01-05", "Completed"),
    (2, "2026-01-10", "Completed"),
    (3, "2026-01-15", "Pending"),
    (4, "2026-02-02", "Completed"),
    (5, "2026-02-12", "Completed"),
    (6, "2026-02-18", "Cancelled"),
    (7, "2026-03-01", "Completed"),
    (8, "2026-03-08", "Pending"),
    (9, "2026-03-15", "Completed"),
    (10, "2026-03-20", "Completed"),
    (1, "2026-04-02", "Completed"),
    (3, "2026-04-10", "Completed"),
    (5, "2026-04-15", "Pending"),
    (7, "2026-05-05", "Completed"),
    (2, "2026-05-12", "Completed")
]


# Sample order items
ORDER_ITEMS = [
    (1, 1, 1, 65000),
    (1, 3, 2, 2500),
    (2, 2, 1, 30000),
    (2, 4, 2, 1500),
    (3, 5, 1, 18000),
    (4, 1, 1, 65000),
    (4, 8, 2, 800),
    (5, 6, 2, 8500),
    (5, 4, 1, 1500),
    (6, 2, 1, 30000),
    (7, 7, 1, 12000),
    (7, 3, 2, 2500),
    (8, 5, 2, 18000),
    (9, 2, 1, 30000),
    (9, 8, 3, 800),
    (10, 1, 1, 65000),
    (10, 6, 1, 8500),
    (11, 3, 3, 2500),
    (11, 4, 2, 1500),
    (12, 1, 1, 65000),
    (12, 2, 1, 30000),
    (13, 7, 1, 12000),
    (13, 8, 5, 800),
    (14, 5, 1, 18000),
    (14, 6, 2, 8500),
    (15, 2, 2, 30000),
    (15, 3, 1, 2500)
]


def insert_if_empty(cursor, table, columns, records):

    cursor.execute(f"SELECT COUNT(*) FROM dbo.{table}")
    count = cursor.fetchone()[0]

    if count > 0:
        print(f"{table}: Already contains {count} records. Skipping.")
        return

    column_names = ", ".join(columns)
    placeholders = ", ".join(["?"] * len(records[0]))

    query = (
        f"INSERT INTO dbo.{table} "
        f"({column_names}) VALUES ({placeholders})"
    )

    cursor.executemany(query, records)

    print(f"{table}: Inserted {len(records)} records.")


def verify_database(cursor):

    print("\nDATABASE VERIFICATION")

    tables = [
        "Customers",
        "Products",
        "Orders",
        "OrderItems"
    ]

    for table in tables:
        cursor.execute(f"SELECT COUNT(*) FROM dbo.{table}")
        count = cursor.fetchone()[0]

        print(f"{table}: {count} rows")

    print("\nFOREIGN KEY RELATIONSHIPS")

    cursor.execute("""
        SELECT
            OBJECT_NAME(parent_object_id) AS ChildTable,
            name AS ForeignKey,
            OBJECT_NAME(referenced_object_id) AS ParentTable
        FROM sys.foreign_keys
        ORDER BY name;
    """)

    for row in cursor.fetchall():
        print(
            f"{row.ChildTable} -> "
            f"{row.ParentTable} ({row.ForeignKey})"
        )


def main():

    connection = None

    try:

        print("Connecting to SQL Server...")

        connection = pyodbc.connect(
            CONNECTION_STRING,
            autocommit=False
        )

        cursor = connection.cursor()

        print("Creating database tables...")

        for query in CREATE_TABLES:
            cursor.execute(query)

        print("All tables created or already exist.")

        print("\nInserting sample data...")

        insert_if_empty(
            cursor,
            "Customers",
            ["CustomerName", "Email", "City", "Country"],
            CUSTOMERS
        )

        insert_if_empty(
            cursor,
            "Products",
            ["ProductName", "Category", "UnitPrice", "StockQuantity"],
            PRODUCTS
        )

        insert_if_empty(
            cursor,
            "Orders",
            ["CustomerID", "OrderDate", "OrderStatus"],
            ORDERS
        )

        insert_if_empty(
            cursor,
            "OrderItems",
            ["OrderID", "ProductID", "Quantity", "UnitPrice"],
            ORDER_ITEMS
        )

        connection.commit()

        verify_database(cursor)

        print("\nSUCCESS: Database setup completed!")

    except Exception as error:

        if connection:
            connection.rollback()

        print("\nDATABASE SETUP FAILED:")
        print(error)

        raise

    finally:

        if connection:
            connection.close()


if __name__ == "__main__":
    main()
