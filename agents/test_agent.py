
import asyncio
import json
from mcp_client.client import MCPToolClient


async def main():
    async with MCPToolClient() as client:

        print("\n========== STEP 1: DATABASE TABLES ==========")
        tables = await client.execute_tool(
            "sql",
            "list_tables",
            {}
        )
        print(json.dumps(tables, indent=2))

        print("\n========== STEP 2: CUSTOMERS TABLE ==========")
        schema = await client.execute_tool(
            "sql",
            "describe_table",
            {
                "table_schema": "dbo",
                "table_name": "Customers"
            }
        )
        print(json.dumps(schema, indent=2))

        print("\n========== STEP 3: CUSTOMER PROFILE ==========")
        profile = await client.execute_tool(
            "analytics",
            "profile_table",
            {
                "table_schema": "dbo",
                "table_name": "Customers"
            }
        )
        print(json.dumps(profile, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
