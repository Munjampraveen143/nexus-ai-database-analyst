
import asyncio
import json
from mcp_client.client import MCPToolClient


async def main():
    async with MCPToolClient() as client:

        print("\n========== DATABASE INTELLIGENCE ==========")

        result = await client.execute_tool(
            "sql",
            "get_database_intelligence",
            {}
        )

        for item in result:
            if item.get("type") == "text":
                data = json.loads(item["text"])
                print(json.dumps(data, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
