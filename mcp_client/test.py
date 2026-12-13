
import asyncio
import time
import json

from mcp_client.client import MCPToolClient


async def main():

    start = time.perf_counter()

    async with MCPToolClient() as client:

        print("\n========== MCP PERFORMANCE TEST ==========")

        # Discover tools
        print("\n1. Discovering tools...")

        discovery_start = time.perf_counter()

        tools = await client.discover_all_tools()

        for server_name, server_tools in tools.items():
            print(f"\n{server_name.upper()} SERVER")

            for tool in server_tools:
                print(f" - {tool['name']}")

        print(
            f"\nDiscovery time: "
            f"{time.perf_counter() - discovery_start:.2f}s"
        )

        # Test repeated SQL calls
        print("\n2. Testing repeated SQL calls...")

        for i in range(1, 4):

            call_start = time.perf_counter()

            result = await client.execute_tool(
                "sql",
                "list_tables",
                {}
            )

            elapsed = time.perf_counter() - call_start

            print(f"Call {i}: {elapsed:.3f}s")

            if i == 1:
                print(json.dumps(result, indent=2))

        # Test Analytics
        print("\n3. Testing Analytics tools...")

        analytics_start = time.perf_counter()

        result = await client.execute_tool(
    "analytics",
    "profile_table",
    {
        "table_name": "Customers",
        "table_schema": "dbo"
    }
)

        print(json.dumps(result, indent=2))

        print(
            f"Analytics time: "
            f"{time.perf_counter() - analytics_start:.2f}s"
        )

    print("\n========== TEST COMPLETED ==========")

    print(
        f"Total time: {time.perf_counter() - start:.2f}s"
    )


if __name__ == "__main__":
    asyncio.run(main())
