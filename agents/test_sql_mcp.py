
import asyncio
import json

from mcp_client.client import MCPToolClient


async def main():

    client = MCPToolClient()

    try:
        print("Connecting to MCP servers...")

        await client.connect()

        print("\nExecuting SQL test...")

        result = await client.execute_tool(
            "sql",
            "execute_sql",
            {
                "query": "SELECT 1 AS TestResult"
            }
        )

        print("\n========== RAW MCP RESPONSE ==========")
        print(json.dumps(result, indent=4, default=str))

    except Exception as exc:
        print("\nMCP TEST FAILED:")
        print(repr(exc))

    finally:
        await client.disconnect()
        print("\nMCP disconnected.")


if __name__ == "__main__":
    asyncio.run(main())
