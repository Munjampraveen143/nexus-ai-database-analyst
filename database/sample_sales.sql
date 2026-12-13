
IF DB_ID('AIAnalystDB') IS NULL
BEGIN
    CREATE DATABASE AIAnalystDB;
END;
GO

USE AIAnalystDB;
GO

IF OBJECT_ID('dbo.OrderItems', 'U') IS NOT NULL
    DROP TABLE dbo.OrderItems;

IF OBJECT_ID('dbo.Orders', 'U') IS NOT NULL
    DROP TABLE dbo.Orders;

IF OBJECT_ID('dbo.Products', 'U') IS NOT NULL
    DROP TABLE dbo.Products;

IF OBJECT_ID('dbo.Customers', 'U') IS NOT NULL
    DROP TABLE dbo.Customers;
GO

CREATE TABLE dbo.Customers (
    CustomerID INT PRIMARY KEY,
    CustomerName VARCHAR(100),
    Email VARCHAR(150),
    City VARCHAR(50),
    Country VARCHAR(50),
    CreatedDate DATE
);

CREATE TABLE dbo.Products (
    ProductID INT PRIMARY KEY,
    ProductName VARCHAR(100),
    Category VARCHAR(50),
    Price DECIMAL(12,2)
);

CREATE TABLE dbo.Orders (
    OrderID INT PRIMARY KEY,
    CustomerID INT NOT NULL,
    OrderDate DATE,
    OrderStatus VARCHAR(30),
    CONSTRAINT FK_Orders_Customers
        FOREIGN KEY (CustomerID)
        REFERENCES dbo.Customers(CustomerID)
);

CREATE TABLE dbo.OrderItems (
    OrderItemID INT PRIMARY KEY,
    OrderID INT NOT NULL,
    ProductID INT NOT NULL,
    Quantity INT,
    UnitPrice DECIMAL(12,2),
    CONSTRAINT FK_OrderItems_Orders
        FOREIGN KEY (OrderID)
        REFERENCES dbo.Orders(OrderID),
    CONSTRAINT FK_OrderItems_Products
        FOREIGN KEY (ProductID)
        REFERENCES dbo.Products(ProductID)
);
GO

INSERT INTO dbo.Customers VALUES
(1, 'Prakash', 'prakash@gmail.com', 'Hyderabad', 'India', '2025-01-10'),
(2, 'Rahul', 'rahul@gmail.com', 'Bangalore', 'India', '2025-02-15'),
(3, 'Anjali', 'anjali@gmail.com', 'Chennai', 'India', '2025-03-20'),
(4, 'Sneha', 'sneha@gmail.com', 'Mumbai', 'India', '2025-04-10'),
(5, 'Arjun', 'arjun@gmail.com', 'Delhi', 'India', '2025-05-05'),
(6, 'Kiran', NULL, 'Hyderabad', 'India', '2025-06-12'),
(7, 'Meera', 'meera@gmail.com', 'Pune', 'India', '2025-07-18'),
(8, 'Vikram', 'vikram@gmail.com', 'Hyderabad', 'India', '2025-08-22');

INSERT INTO dbo.Products VALUES
(101, 'Laptop', 'Electronics', 55000),
(102, 'Mobile', 'Electronics', 25000),
(103, 'Keyboard', 'Accessories', 1200),
(104, 'Mouse', 'Accessories', 700),
(105, 'Monitor', 'Electronics', 12000);

INSERT INTO dbo.Orders VALUES
(1001, 1, '2025-01-10', 'Completed'),
(1002, 2, '2025-01-15', 'Completed'),
(1003, 3, '2025-02-10', 'Completed'),
(1004, 1, '2025-02-20', 'Completed'),
(1005, 4, '2025-03-12', 'Completed'),
(1006, 5, '2025-03-25', 'Pending'),
(1007, 6, '2025-04-10', 'Completed'),
(1008, 7, '2025-04-20', 'Cancelled'),
(1009, 8, '2025-05-15', 'Completed'),
(1010, 2, '2025-05-25', 'Completed');

INSERT INTO dbo.OrderItems VALUES
(1, 1001, 101, 1, 55000),
(2, 1001, 103, 2, 1200),
(3, 1002, 102, 1, 25000),
(4, 1003, 104, 3, 700),
(5, 1004, 101, 1, 55000),
(6, 1005, 105, 2, 12000),
(7, 1006, 102, 1, 25000),
(8, 1007, 103, 4, 1200),
(9, 1008, 104, 2, 700),
(10, 1009, 101, 1, 55000),
(11, 1010, 105, 1, 12000),
(12, 1010, 103, 2, 1200);
GO
