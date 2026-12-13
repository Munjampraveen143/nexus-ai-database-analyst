
from datetime import datetime, timezone

from agents.tool_executor import ToolExecutor


class DashboardService:
    """
    Reads dashboard data through the existing SQL MCP server.
    This service owns its own ToolExecutor instance.
    """

    def __init__(self):
        self.tool_executor = ToolExecutor()

    async def _execute_query(self, query: str) -> dict:
        result = await self.tool_executor.execute(
            "execute_sql",
            {"query": query},
            self.tool_executor.tool_mapping
        )

        decoded = self.tool_executor.decode_response(result)

        # Some MCP implementations return JSON inside a text block.
        if isinstance(decoded, str):
            import json
            decoded = json.loads(decoded)

        if not isinstance(decoded, dict):
            raise RuntimeError(
                f"Unexpected SQL MCP response: {decoded}"
            )

        if not decoded.get("success"):
            raise RuntimeError(
                decoded.get("error", "SQL query execution failed.")
            )

        return decoded

    async def _run_dashboard_queries(self) -> dict:
        queries = {
            "kpis": """
                SELECT
                    (SELECT COUNT(*) FROM dbo.Customers) AS TotalCustomers,
                    (SELECT COUNT(*) FROM dbo.Products) AS TotalProducts,
                    (SELECT COUNT(*) FROM dbo.Orders) AS TotalOrders,
                    (
                        SELECT COALESCE(
                            SUM(oi.Quantity * oi.UnitPrice), 0
                        )
                        FROM dbo.OrderItems oi
                    ) AS TotalRevenue,
                    (
                        SELECT COALESCE(SUM(oi.Quantity), 0)
                        FROM dbo.OrderItems oi
                    ) AS TotalUnitsSold,
                    (
                        SELECT COUNT(DISTINCT oi.OrderID)
                        FROM dbo.OrderItems oi
                    ) AS OrdersWithSales
            """,

            "top_customers": """
                SELECT TOP (5)
                    c.CustomerName,
                    c.City,
                    COUNT(DISTINCT o.OrderID) AS TotalOrders,
                    COALESCE(
                        SUM(oi.Quantity * oi.UnitPrice), 0
                    ) AS TotalRevenue
                FROM dbo.Customers c
                INNER JOIN dbo.Orders o
                    ON c.CustomerID = o.CustomerID
                INNER JOIN dbo.OrderItems oi
                    ON o.OrderID = oi.OrderID
                GROUP BY c.CustomerID, c.CustomerName, c.City
                ORDER BY TotalOrders DESC, TotalRevenue DESC
            """,

            "top_cities": """
                SELECT TOP (5)
                    c.City,
                    COALESCE(
                        SUM(oi.Quantity * oi.UnitPrice), 0
                    ) AS TotalSales,
                    COUNT(DISTINCT o.OrderID) AS TotalOrders
                FROM dbo.Customers c
                INNER JOIN dbo.Orders o
                    ON c.CustomerID = o.CustomerID
                INNER JOIN dbo.OrderItems oi
                    ON o.OrderID = oi.OrderID
                GROUP BY c.City
                ORDER BY TotalSales DESC
            """,

            "top_products": """
                SELECT TOP (5)
                    p.ProductName,
                    p.Category,
                    COALESCE(
                        SUM(oi.Quantity * oi.UnitPrice), 0
                    ) AS TotalRevenue,
                    COALESCE(SUM(oi.Quantity), 0) AS UnitsSold
                FROM dbo.Products p
                INNER JOIN dbo.OrderItems oi
                    ON p.ProductID = oi.ProductID
                GROUP BY p.ProductID, p.ProductName, p.Category
                ORDER BY TotalRevenue DESC
            """,

            "product_regions": """
                SELECT TOP (10)
                    p.ProductName,
                    c.Country,
                    COALESCE(
                        SUM(oi.Quantity * oi.UnitPrice), 0
                    ) AS TotalSales,
                    COALESCE(SUM(oi.Quantity), 0) AS UnitsSold
                FROM dbo.Products p
                INNER JOIN dbo.OrderItems oi
                    ON p.ProductID = oi.ProductID
                INNER JOIN dbo.Orders o
                    ON oi.OrderID = o.OrderID
                INNER JOIN dbo.Customers c
                    ON o.CustomerID = c.CustomerID
                GROUP BY p.ProductID, p.ProductName, c.Country
                ORDER BY TotalSales DESC
            """,

            "monthly_revenue": """
                SELECT
                    CONVERT(char(7), o.OrderDate, 126) AS RevenueMonth,
                    COALESCE(
                        SUM(oi.Quantity * oi.UnitPrice), 0
                    ) AS TotalRevenue
                FROM dbo.Orders o
                INNER JOIN dbo.OrderItems oi
                    ON o.OrderID = oi.OrderID
                GROUP BY
                    YEAR(o.OrderDate),
                    MONTH(o.OrderDate),
                    CONVERT(char(7), o.OrderDate, 126)
                ORDER BY
                    YEAR(o.OrderDate),
                    MONTH(o.OrderDate)
            """,

            "country_revenue": """
                SELECT
                    c.Country,
                    COALESCE(
                        SUM(oi.Quantity * oi.UnitPrice), 0
                    ) AS TotalRevenue,
                    COUNT(DISTINCT o.OrderID) AS TotalOrders
                FROM dbo.Customers c
                INNER JOIN dbo.Orders o
                    ON c.CustomerID = o.CustomerID
                INNER JOIN dbo.OrderItems oi
                    ON o.OrderID = oi.OrderID
                GROUP BY c.Country
                ORDER BY TotalRevenue DESC
            """,

            "category_revenue": """
                SELECT
                    p.Category,
                    COALESCE(
                        SUM(oi.Quantity * oi.UnitPrice), 0
                    ) AS TotalRevenue,
                    COALESCE(SUM(oi.Quantity), 0) AS UnitsSold
                FROM dbo.Products p
                INNER JOIN dbo.OrderItems oi
                    ON p.ProductID = oi.ProductID
                GROUP BY p.Category
                ORDER BY TotalRevenue DESC
            """,

            "recent_orders": """
                SELECT TOP (10)
                    o.OrderID,
                    c.CustomerName,
                    c.City,
                    c.Country,
                    o.OrderDate,
                    o.OrderStatus,
                    COALESCE(
                        SUM(oi.Quantity * oi.UnitPrice), 0
                    ) AS OrderTotal
                FROM dbo.Orders o
                INNER JOIN dbo.Customers c
                    ON o.CustomerID = c.CustomerID
                LEFT JOIN dbo.OrderItems oi
                    ON o.OrderID = oi.OrderID
                GROUP BY
                    o.OrderID,
                    c.CustomerName,
                    c.City,
                    c.Country,
                    o.OrderDate,
                    o.OrderStatus
                ORDER BY o.OrderDate DESC, o.OrderID DESC
            """
        }

        dashboard_data = {}

        for name, query in queries.items():
            dashboard_data[name] = await self._execute_query(query)

        return dashboard_data

    async def get_overview(self) -> dict:
        try:
            await self.tool_executor.connect()
            await self.tool_executor.discover_tools()

            data = await self._run_dashboard_queries()

            kpi_rows = data["kpis"].get("rows", [])
            kpis = kpi_rows[0] if kpi_rows else {}

            total_revenue = float(kpis.get("TotalRevenue") or 0)
            orders_with_sales = int(kpis.get("OrdersWithSales") or 0)

            average_order_value = (
                total_revenue / orders_with_sales
                if orders_with_sales
                else 0
            )

            kpis["AverageOrderValue"] = round(
                average_order_value, 2
            )

            return {
                "success": True,
                "generated_at": datetime.now(
                    timezone.utc
                ).isoformat(),
                "database": "AIAnalystDB",
                "refresh_interval_seconds": 30,
                "kpis": kpis,
                "charts": {
                    name: result
                    for name, result in data.items()
                    if name != "kpis"
                }
            }

        finally:
            await self.tool_executor.disconnect()


dashboard_service = DashboardService()
