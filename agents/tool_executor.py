import asyncio
import json

from mcp_client.client import MCPToolClient
from semantic_model.model_builder import SemanticModelBuilder


class ToolExecutor:

    ANALYTICS_TOOL_NAMES = {
        "profile_table",
        "detect_missing_values",
        "detect_duplicate_rows",
        "get_descriptive_statistics",
        "detect_business_duplicates",
        "analyze_categorical_columns",
        "analyze_numeric_columns",
        "analyze_text_quality",
        "analyze_date_columns",
        "calculate_data_quality_score",
    }

    def __init__(self):
        self.mcp_client = MCPToolClient()

        self.table_catalog = []
        self.semantic_builder = SemanticModelBuilder()
        self.semantic_model = None

        self.discovered_tools = {}
        self.tool_mapping = {}

        self._connected = False
        self._discovery_complete = False
        self._ollama_tools = None

        self._connection_lock = asyncio.Lock()
        self._discovery_lock = asyncio.Lock()

    # ============================================================
    # CONNECTION MANAGEMENT
    # ============================================================

    async def connect(self):
        async with self._connection_lock:
            if self._connected:
                return

            await self.mcp_client.connect()
            self._connected = True

    async def disconnect(self):
        async with self._connection_lock:
            if not self._connected:
                return

            try:
                await self.mcp_client.disconnect()
            finally:
                self._connected = False

    # ============================================================
    # MCP RESPONSE PARSER
    # ============================================================

    @staticmethod
    def decode_response(result):

        if isinstance(result, dict):
            return result

        if isinstance(result, list):

            for item in result:

                if not isinstance(item, dict):
                    continue

                if item.get("type") != "text":
                    continue

                content = item.get("text", "")

                try:
                    return json.loads(content)
                except (json.JSONDecodeError, TypeError):
                    continue

            return {
                "success": False,
                "error": "Unable to decode MCP response"
            }

        if isinstance(result, str):

            try:
                return json.loads(result)
            except json.JSONDecodeError:
                return {
                    "success": False,
                    "error": result
                }

        return {
            "success": False,
            "error": "Unsupported MCP response"
        }

    # ============================================================
    # TABLE DISCOVERY
    # ============================================================

    async def discover_table_catalog(self):

        result = await self.mcp_client.execute_tool(
            "sql",
            "list_tables",
            {}
        )

        data = self.decode_response(result)

        if isinstance(data, list):
            tables = data

        elif isinstance(data, dict):
            tables = data.get("tables", [])

        else:
            tables = []

        catalog = [
            table for table in tables
            if (
                isinstance(table, dict)
                and table.get("table_name")
                and table.get("table_schema")
            )
        ]

        if not catalog:
            raise RuntimeError(
                "Database table discovery returned no tables."
            )

        self.table_catalog = catalog
        return self.table_catalog

    # ============================================================
    # SEMANTIC MODEL
    # ============================================================

    def build_semantic_model(self):

        self.semantic_model = self.semantic_builder.build_model()

        if not isinstance(self.semantic_model, dict):
            raise RuntimeError(
                "Semantic model builder returned an invalid model."
            )

        if not self.semantic_model.get("tables"):
            raise RuntimeError(
                "Semantic model contains no database tables."
            )

        return self.semantic_model

    # ============================================================
    # TABLE NAME VALIDATION
    # ============================================================

    def resolve_semantic_table(self, table_name):

        if (
            not isinstance(table_name, str)
            or not table_name.strip()
        ):
            raise ValueError("Invalid table name.")

        table_name = (
            table_name.strip()
            .replace("[", "")
            .replace("]", "")
        )

        if "." in table_name:

            schema, name = table_name.split(".", 1)

            matches = [
                table for table in self.table_catalog
                if (
                    table["table_schema"].lower() == schema.lower()
                    and table["table_name"].lower() == name.lower()
                )
            ]

        else:

            matches = [
                table for table in self.table_catalog
                if table["table_name"].lower() == table_name.lower()
            ]

        if len(matches) != 1:
            raise ValueError(
                f"Unknown or ambiguous table: {table_name}"
            )

        table = matches[0]

        return (
            f'{table["table_schema"]}.'
            f'{table["table_name"]}'
        )

    # ============================================================
    # LOCAL SEMANTIC TOOLS
    # ============================================================

    def get_local_tool_definitions(self):

        return [
            {
                "type": "function",
                "function": {
                    "name": "get_semantic_model",
                    "description": (
                        "Retrieve database tables, columns, primary keys "
                        "and foreign-key relationships."
                    ),
                    "parameters": {
                        "type": "object",
                        "properties": {},
                        "required": []
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "find_join_path",
                    "description": (
                        "Find the shortest verified foreign-key JOIN path "
                        "between two database tables."
                    ),
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "start_table": {"type": "string"},
                            "target_table": {"type": "string"}
                        },
                        "required": [
                            "start_table",
                            "target_table"
                        ]
                    }
                }
            }
        ]

    # ============================================================
    # BUILD OLLAMA TOOL DEFINITIONS
    # ============================================================

    def _build_ollama_tools(self):

        ollama_tools = []
        self.tool_mapping = {}

        for server_name, server_tools in self.discovered_tools.items():

            for tool in server_tools:

                name = tool["name"]

                if name in self.tool_mapping:
                    raise ValueError(
                        f"Duplicate MCP tool name: {name}"
                    )

                self.tool_mapping[name] = server_name

                ollama_tools.append({
                    "type": "function",
                    "function": {
                        "name": name,
                        "description": tool.get("description", ""),
                        "parameters": tool.get("inputSchema", {})
                    }
                })

        for tool in self.get_local_tool_definitions():

            name = tool["function"]["name"]

            if name in self.tool_mapping:
                raise ValueError(
                    f"Duplicate local tool name: {name}"
                )

            self.tool_mapping[name] = "local"
            ollama_tools.append(tool)

        self._ollama_tools = ollama_tools
        return ollama_tools

    # ============================================================
    # DISCOVER MCP TOOLS
    # ============================================================

    async def discover_tools(self, force=False):

        async with self._discovery_lock:

            # Reuse metadata when the same ToolExecutor instance
            # handles another request.
            #
            # MCP connections are still opened separately by connect().
            # Tool discovery and semantic model construction are skipped.

            if (
                self._discovery_complete
                and not force
                and self._ollama_tools is not None
            ):
                return (
                    self._ollama_tools,
                    self.tool_mapping
                )

            discovered = (
                await self.mcp_client.discover_all_tools()
            )

            if not isinstance(discovered, dict):
                raise RuntimeError(
                    "MCP tool discovery returned invalid data."
                )

            self.discovered_tools = discovered

            await self.discover_table_catalog()
            self.build_semantic_model()

            ollama_tools = self._build_ollama_tools()

            self._discovery_complete = True

            return ollama_tools, self.tool_mapping

    # ============================================================
    # TOOL SCHEMA LOOKUP
    # ============================================================

    def get_tool_schema(self, tool_name):

        for server_name, server_tools in self.discovered_tools.items():

            for tool in server_tools:

                if tool["name"] == tool_name:

                    return {
                        "server": server_name,
                        "name": tool_name,
                        "description": tool.get("description", ""),
                        "schema": tool.get("inputSchema", {})
                    }

        raise ValueError(
            f"MCP tool not discovered: {tool_name}"
        )

    def get_sql_tool_schema(self):

        tool = self.get_tool_schema("execute_sql")

        return tool["server"], tool["schema"]

    # ============================================================
    # ANALYTICS TOOL SCHEMAS
    # ============================================================

    def get_analytics_tool_schemas(self):

        available = []

        for server_name, server_tools in self.discovered_tools.items():

            for tool in server_tools:

                name = tool["name"]

                if name not in self.ANALYTICS_TOOL_NAMES:
                    continue

                available.append({
                    "server": server_name,
                    "name": name,
                    "description": tool.get("description", ""),
                    "schema": tool.get("inputSchema", {})
                })

        return available

    # ============================================================
    # VALIDATE ANALYTICS ARGUMENTS
    # ============================================================

    def validate_analytics_arguments(
        self,
        tool_name,
        arguments,
        selected_table
    ):

        if tool_name not in self.ANALYTICS_TOOL_NAMES:
            raise ValueError(
                f"Tool is not an approved Analytics tool: {tool_name}"
            )

        tool_info = self.get_tool_schema(tool_name)
        schema = tool_info["schema"]

        properties = schema.get("properties", {})
        required = schema.get("required", [])

        if not isinstance(arguments, dict):
            raise ValueError(
                "Tool arguments must be a JSON object."
            )

        arguments = arguments.copy()

        unknown = set(arguments) - set(properties)

        if unknown:
            raise ValueError(
                f"Unsupported arguments for {tool_name}: {unknown}"
            )

        full_name = self.resolve_semantic_table(selected_table)

        table_schema, table_name = full_name.split(".", 1)

        for key in properties:

            normalized = key.lower()

            if normalized in {"table_name", "tablename"}:
                arguments[key] = table_name

            elif normalized in {
                "table_schema",
                "schema_name",
                "schemaname"
            }:
                arguments[key] = table_schema

            elif normalized in {
                "full_table_name",
                "table_full_name"
            }:
                arguments[key] = full_name

        missing = [
            key for key in required
            if key not in arguments
        ]

        if missing:
            raise ValueError(
                f"Missing required arguments for "
                f"{tool_name}: {missing}"
            )

        return arguments

    # ============================================================
    # DESCRIBE TABLE ARGUMENTS
    # ============================================================

    def resolve_table_schema(self, arguments):

        arguments = arguments.copy()

        table_name = arguments.get("table_name")

        if not table_name:
            return arguments

        full_name = self.resolve_semantic_table(table_name)

        schema, name = full_name.split(".", 1)

        arguments["table_schema"] = schema
        arguments["table_name"] = name

        return arguments

    # ============================================================
    # LOCAL SEMANTIC TOOL EXECUTION
    # ============================================================

    def execute_local_tool(self, tool_name, arguments):

        if self.semantic_model is None:
            self.build_semantic_model()

        if tool_name == "get_semantic_model":

            return json.dumps(
                self.semantic_model,
                default=str,
                indent=2
            )

        if tool_name == "find_join_path":

            start_table = self.resolve_semantic_table(
                arguments["start_table"]
            )

            target_table = self.resolve_semantic_table(
                arguments["target_table"]
            )

            path = self.semantic_builder.find_join_path(
                start_table,
                target_table
            )

            if (
                not path
                and start_table.lower() != target_table.lower()
            ):
                return json.dumps({
                    "success": False,
                    "error": (
                        f"No verified JOIN path between "
                        f"{start_table} and {target_table}."
                    ),
                    "join_path": [],
                    "total_joins": 0
                })

            return json.dumps({
                "success": True,
                "start_table": start_table,
                "target_table": target_table,
                "total_joins": len(path),
                "join_path": path
            }, default=str, indent=2)

        raise ValueError(
            f"Unknown local tool: {tool_name}"
        )

    # ============================================================
    # EXECUTE MCP OR LOCAL TOOL
    # ============================================================

    async def execute(
        self,
        tool_name,
        arguments,
        tool_mapping=None
    ):

        mapping = (
            self.tool_mapping
            if tool_mapping is None
            else tool_mapping
        )

        server_name = mapping.get(tool_name)

        if not server_name:
            raise ValueError(
                f"Unknown tool: {tool_name}"
            )

        if not isinstance(arguments, dict):
            raise ValueError(
                "Tool arguments must be a JSON object."
            )

        arguments = arguments.copy()

        if server_name == "local":
            return self.execute_local_tool(
                tool_name,
                arguments
            )

        if tool_name == "describe_table":
            arguments = self.resolve_table_schema(arguments)

        return await self.mcp_client.execute_tool(
            server_name,
            tool_name,
            arguments
        )
