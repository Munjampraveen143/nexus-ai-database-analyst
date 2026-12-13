
import asyncio

from agents.tool_executor import ToolExecutor


async def main():

    executor = ToolExecutor()

    try:
        await executor.connect()

        ollama_tools, mapping = (
            await executor.discover_tools()
        )

        analytics_tools = (
            executor.get_analytics_tool_schemas()
        )

        print("\n========== ANALYTICS TOOL DISCOVERY ==========")

        for tool in analytics_tools:
            print(
                f"{tool['name']} | "
                f"Server: {tool['server']}"
            )

        print("\nTotal Analytics tools:", len(analytics_tools))

        print("\n========== VALIDATION ==========")

        expected = executor.ANALYTICS_TOOL_NAMES

        discovered = {
            tool["name"] for tool in analytics_tools
        }

        missing = expected - discovered

        if missing:
            print("Missing tools:", missing)
        else:
            print("All 10 Analytics MCP tools discovered.")

    finally:
        await executor.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
