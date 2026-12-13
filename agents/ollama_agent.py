
import os
import re
import json
import time

from dotenv import load_dotenv
from ollama import AsyncClient

from agents.prompts import SYSTEM_PROMPT
from agents.tool_executor import ToolExecutor
from security.sql_validator import validate_sql


load_dotenv()


class DatabaseAnalystAgent:

    # ============================================================
    # CONFIGURATION
    # ============================================================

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

    COUNTRY_TABLES = [
        "dbo.Customers",
        "dbo.Orders",
        "dbo.OrderItems",
    ]

    def __init__(self):

        self.model = os.getenv("OLLAMA_MODEL", "qwen2.5:7b")

        self.ollama = AsyncClient(
            host=os.getenv(
                "OLLAMA_HOST",
                "http://localhost:11434"
            )
        )

        self.tool_executor = ToolExecutor()

        self.fast_mode = (
            os.getenv("AI_ANALYST_FAST_MODE", "true").lower()
            == "true"
        )

        self.keep_alive = os.getenv(
            "OLLAMA_KEEP_ALIVE",
            "10m"
        )

        self.fast_num_predict = int(
            os.getenv("OLLAMA_FAST_NUM_PREDICT", "350")
        )

        self.deep_num_predict = int(
            os.getenv("OLLAMA_DEEP_NUM_PREDICT", "900")
        )

    # ============================================================
    # TIMING AND OLLAMA
    # ============================================================

    @staticmethod
    def elapsed(start):
        return round(time.perf_counter() - start, 3)

    async def chat(self, messages, json_mode=False, deep=False):

        options = {
            "temperature": 0,
            "num_predict": (
                self.deep_num_predict
                if deep
                else self.fast_num_predict
            )
        }

        kwargs = {
            "model": self.model,
            "messages": messages,
            "keep_alive": self.keep_alive,
            "options": options,
        }

        if json_mode:
            kwargs["format"] = "json"

        response = await self.ollama.chat(**kwargs)

        return response.message.content or ""

    # ============================================================
    # COMMON HELPERS
    # ============================================================

    def decode_mcp_response(self, result):
        return self.tool_executor.decode_response(result)

    @staticmethod
    def parse_json_response(content):

        content = (content or "").strip()

        match = re.search(
            r"```(?:json)?\s*(.*?)```",
            content,
            re.IGNORECASE | re.DOTALL
        )

        if match:
            content = match.group(1).strip()

        return json.loads(content)

    @staticmethod
    def add_history(
        history,
        tool,
        arguments,
        status,
        result=None,
        error=None
    ):

        item = {
            "tool": tool,
            "arguments": arguments,
            "status": status
        }

        if result is not None:
            item["result"] = result

        if error is not None:
            item["error"] = str(error)

        history.append(item)

    # ============================================================
    # SQL SERVER SYNTAX
    # ============================================================

    @staticmethod
    def enforce_sql_server_syntax(sql):

        if not isinstance(sql, str) or not sql.strip():
            raise ValueError("SQL query is empty.")

        sql = sql.strip().rstrip(";").rstrip()

        limit_match = re.search(
            r"\bLIMIT\s+(.+?)\s*$",
            sql,
            flags=re.IGNORECASE | re.DOTALL
        )

        if not limit_match:

            if re.search(r"\bLIMIT\b", sql, re.IGNORECASE):
                raise ValueError(
                    "LIMIT is not supported by SQL Server. "
                    "Use TOP or OFFSET/FETCH."
                )

            return sql

        limit_expression = limit_match.group(1).strip()

        if not re.fullmatch(r"\d+", limit_expression):
            raise ValueError(
                "Unsupported LIMIT syntax. Use SQL Server TOP N "
                "or OFFSET/FETCH."
            )

        limit_value = int(limit_expression)

        if limit_value <= 0:
            raise ValueError("LIMIT must be a positive integer.")

        query_without_limit = sql[:limit_match.start()].rstrip()

        select_match = re.match(
            r"^\s*SELECT\s+",
            query_without_limit,
            flags=re.IGNORECASE
        )

        if not select_match:
            raise ValueError(
                "Automatic LIMIT conversion only supports a simple "
                "SELECT statement. Regenerate using SQL Server syntax."
            )

        distinct_match = re.match(
            r"^(\s*SELECT\s+DISTINCT\s+)",
            query_without_limit,
            flags=re.IGNORECASE
        )

        if distinct_match:

            corrected = (
                query_without_limit[:distinct_match.end()]
                + f"TOP {limit_value} "
                + query_without_limit[distinct_match.end():]
            )

        else:

            corrected = re.sub(
                r"^(\s*SELECT\s+)",
                rf"\g<1>TOP {limit_value} ",
                query_without_limit,
                count=1,
                flags=re.IGNORECASE
            )

        return corrected.strip()

    # ============================================================
    # WORKFLOW DETECTION
    # ============================================================

    @staticmethod
    def is_comprehensive_data_quality_request(question):

        question = (question or "").lower()

        phrases = [
            "overall data quality",
            "complete data quality",
            "comprehensive data quality",
            "full data quality",
            "data quality audit",
            "complete data profiling",
            "full data profiling",
            "profile my entire table",
            "complete table analysis",
            "complete table audit",
            "full table analysis",
            "comprehensive analysis",
        ]

        if any(phrase in question for phrase in phrases):
            return True

        dimensions = [
            any(word in question for word in [
                "missing", "null", "blank"
            ]),
            any(word in question for word in [
                "duplicate", "duplicates"
            ]),
            any(word in question for word in [
                "unique", "distinct"
            ]),
            any(word in question for word in [
                "statistics", "outlier", "numeric"
            ]),
            any(word in question for word in [
                "text quality", "whitespace", "categorical"
            ]),
            any(word in question for word in [
                "date quality", "future dates"
            ]),
        ]

        has_data_quality = (
            "data quality" in question
            or "data profiling" in question
        )

        return (
            (has_data_quality and sum(dimensions) >= 1)
            or sum(dimensions) >= 3
        )

    @staticmethod
    def requires_analytics(question):

        question = (question or "").lower()

        keywords = [
            "data quality",
            "data profiling",
            "profile table",
            "profile my table",
            "missing values",
            "null values",
            "duplicate records",
            "duplicate rows",
            "business duplicates",
            "categorical analysis",
            "numeric statistics",
            "text quality",
            "date quality",
            "outliers",
            "quality score",
            "data quality audit",
            "table quality",
            "comprehensive analysis",
            "comprehensive profiling",
        ]

        return any(word in question for word in keywords)

    @staticmethod
    def requires_sql(question):

        question = (question or "").lower()

        keywords = [
            "sql mcp",
            "execute sql",
            "generate sql",
            "revenue",
            "total sales",
            "sales by",
            "group by",
            "join paths",
            "business intelligence",
            "business aggregation",
            "aggregate",
            "aggregation",
            "calculate total",
            "calculate revenue",
            "revenue by",
            "sum of",
            "average by",
            "average order",
            "average spending",
            "average value",
            "count by",
            "total amount",
            "total order value",
            "sales analysis",
            "revenue analysis",
            "business analysis",
            "top customers",
            "highest selling",
            "most ordered",
            "least ordered",
            "order count",
            "total orders",
            "customer count",
            "total customers",
            "product sales",
            "revenue contribution",
            "contribution percentage",
            "top products",
            "top 5",
            "top 10",
            "top 20",
            "highest revenue",
            "highest sales",
            "units sold",
            "total units",
            "total quantity",
            "quantity sold",
            "customer-wise",
            "product-wise",
            "country-wise",
            "city-wise",
            "category-wise",
            "by country",
            "by city",
            "by category",
            "by product",
            "by customer",
            "top cities",
            "top countries",
            "top products by",
            "number of orders",
            "number of customers",
            "average order value",
            "aov",
            "revenue per customer",
            "sales per customer",
        ]

        return any(keyword in question for keyword in keywords)

    @staticmethod
    def is_country_analysis_request(question):

        question = (question or "").lower()

        has_country = any(
            word in question
            for word in [
                "country",
                "countries",
                "country-wise"
            ]
        )

        has_metric = any(
            word in question
            for word in [
                "revenue",
                "sales",
                "order",
                "customer",
                "unit",
                "quantity",
                "amount",
                "aov",
                "contribution",
                "percentage"
            ]
        )

        return has_country and has_metric

    @staticmethod
    def is_revenue_by_country_request(question):

        question = (question or "").lower()

        has_revenue = any(
            word in question
            for word in [
                "revenue",
                "sales",
                "sales amount",
                "total amount",
                "order value"
            ]
        )

        has_country = any(
            word in question
            for word in ["country", "countries"]
        )

        return has_revenue and has_country

    # ============================================================
    # REQUESTED COUNTRY METRICS
    # ============================================================

    @staticmethod
    def get_requested_country_metrics(question):

        q = (question or "").lower()

        metrics = []

        wants_aov = any(term in q for term in [
            "average order value",
            "average order",
            "aov"
        ])

        wants_revenue = any(term in q for term in [
            "revenue",
            "sales",
            "sales amount",
            "total amount",
            "order value",
            "revenue share",
            "revenue contribution"
        ])

        wants_orders = any(term in q for term in [
            "total orders",
            "number of orders",
            "order count",
            "count of orders",
            "orders",
            "number of purchases"
        ])

        wants_customers = any(term in q for term in [
            "total customers",
            "number of customers",
            "customer count",
            "count of customers",
            "customers"
        ])

        wants_units = any(term in q for term in [
            "units sold",
            "total units",
            "total quantity",
            "quantity sold",
            "quantity"
        ])

        wants_contribution = any(term in q for term in [
            "contribution percentage",
            "revenue contribution",
            "revenue percentage",
            "percentage contribution",
            "percentage of revenue",
            "revenue share"
        ])

        if wants_revenue or wants_aov or wants_contribution:
            metrics.append("TotalRevenue")

        if wants_orders or wants_aov:
            metrics.append("TotalOrders")

        if wants_customers:
            metrics.append("TotalCustomers")

        if wants_units:
            metrics.append("UnitsSold")

        if wants_aov:
            metrics.append("AverageOrderValue")

        if wants_contribution:
            metrics.append("RevenueContributionPercentage")

        return list(dict.fromkeys(metrics))

    # ============================================================
    # TABLE IDENTIFICATION
    # ============================================================

    def identify_table_deterministically(
        self,
        question,
        semantic_model
    ):

        tables = semantic_model.get("tables", {})
        question_lower = question.lower()

        if not tables:
            return None

        for table_name in tables:

            if table_name.lower() in question_lower:
                return table_name

        for table_name in tables:

            short_name = table_name.split(".")[-1].lower()

            if re.search(
                rf"\b{re.escape(short_name)}\b",
                question_lower
            ):
                return table_name

        aliases = {
            "customer": [
                "customer", "customers", "client", "clients"
            ],
            "product": [
                "product", "products", "item", "items"
            ],
            "order": [
                "order", "orders", "purchase", "purchases"
            ],
        }

        for table_name in tables:

            short_name = table_name.split(".")[-1].lower()

            for root, words in aliases.items():

                if root in short_name and any(
                    re.search(
                        rf"\b{re.escape(word)}\b",
                        question_lower
                    )
                    for word in words
                ):
                    return table_name

        return None

    # ============================================================
    # TABLE SELECTION
    # ============================================================

    async def identify_relevant_tables(
        self,
        question,
        semantic_model
    ):

        schema = semantic_model.get("tables", {})

        if not schema:
            raise RuntimeError("Semantic model contains no tables.")

        if self.is_country_analysis_request(question):

            missing = [
                table for table in self.COUNTRY_TABLES
                if table not in schema
            ]

            if missing:
                raise RuntimeError(
                    "Required country-analysis tables are missing: "
                    + ", ".join(missing)
                )

            return {
                "tables": self.COUNTRY_TABLES.copy(),
                "reason": (
                    "Country analysis uses Customers.Country and "
                    "the Orders and OrderItems relationships."
                )
            }

        selected = self.identify_table_deterministically(
            question,
            semantic_model
        )

        if selected and (
            self.requires_analytics(question)
            or self.is_comprehensive_data_quality_request(question)
        ):
            return {
                "tables": [selected],
                "reason": "Selected from explicit table reference."
            }

        prompt = f"""
You are an expert Microsoft SQL Server database analyst.

Identify all tables needed to answer the user's question.

QUESTION:
{question}

AVAILABLE DATABASE TABLES AND COLUMNS:
{json.dumps(schema, indent=2, default=str)}

RULES:
1. Use exact fully qualified table names.
2. Never invent tables or columns.
3. Include intermediary tables for JOIN operations.
4. For data-quality questions, include the analyzed table.
5. Do not select unrelated tables.
6. Return valid JSON only.

FORMAT:
{{
    "tables": ["dbo.Customers", "dbo.Orders"],
    "reason": "Explanation"
}}
"""

        content = await self.chat(
            [{"role": "user", "content": prompt}],
            json_mode=True
        )

        data = self.parse_json_response(content)
        selected = data.get("tables", [])

        if not isinstance(selected, list) or not selected:
            raise ValueError("No relevant tables identified.")

        resolved = []

        for table in selected:

            resolved_name = (
                self.tool_executor.resolve_semantic_table(table)
            )

            if resolved_name not in resolved:
                resolved.append(resolved_name)

        return {
            "tables": resolved,
            "reason": data.get("reason", "")
        }

    # ============================================================
    # EXECUTION PLANNING
    # ============================================================

    def build_deterministic_plan(
        self,
        question,
        table_selection,
        analytics_tools
    ):

        comprehensive = (
            self.is_comprehensive_data_quality_request(question)
        )

        analytics_required = (
            self.requires_analytics(question) or comprehensive
        )

        sql_required = self.requires_sql(question)

        if not analytics_required and not sql_required:
            return None

        if analytics_required and sql_required:
            mode = "hybrid"
        elif analytics_required:
            mode = "analytics"
        else:
            mode = "sql"

        calls = []

        if comprehensive:

            available = {
                item["name"] for item in analytics_tools
            }

            missing = self.ANALYTICS_TOOL_NAMES - available

            if missing:
                raise RuntimeError(
                    "Analytics MCP tools missing: "
                    + ", ".join(sorted(missing))
                )

            calls = [
                {"tool": name, "arguments": {}}
                for name in sorted(self.ANALYTICS_TOOL_NAMES)
            ]

        return {
            "mode": mode,
            "reason": "Workflow selected using deterministic detection.",
            "analytics_table": (
                table_selection["tables"][0]
                if analytics_required else None
            ),
            "analytics_tool_calls": calls,
            "analytics_required": analytics_required,
            "sql_required": sql_required,
            "comprehensive_data_quality": comprehensive,
        }

    async def plan_analysis(
        self,
        question,
        semantic_model,
        table_selection,
        analytics_tools
    ):

        deterministic = self.build_deterministic_plan(
            question,
            table_selection,
            analytics_tools
        )

        if deterministic is not None:
            return deterministic

        available_analytics = [
            {
                "name": item["name"],
                "description": item.get("description", ""),
                "input_schema": item.get("schema", {})
            }
            for item in analytics_tools
        ]

        prompt = f"""
You are an intelligent database analyst and MCP execution planner.

USER QUESTION:
{question}

SELECTED TABLES:
{json.dumps(table_selection, indent=2, default=str)}

DATABASE METADATA:
{json.dumps(semantic_model.get("tables", {}), indent=2, default=str)}

AVAILABLE ANALYTICS MCP TOOLS:
{json.dumps(available_analytics, indent=2, default=str)}

RULES:
1. Choose analytics for data quality and profiling.
2. Choose SQL for business aggregation and SQL questions.
3. Choose hybrid when both are needed.
4. Use only available Analytics tool names.
5. Use exact selected table names.
6. Comprehensive data quality requests require all ten tools.
7. Revenue and business aggregation require SQL.
8. Do not generate SQL in this plan.
9. Return valid JSON only.

FORMAT:
{{
    "mode": "sql",
    "reason": "Explanation",
    "analytics_table": null,
    "analytics_tool_calls": [],
    "sql_required": true
}}
"""

        content = await self.chat(
            [{"role": "user", "content": prompt}],
            json_mode=True
        )

        plan = self.parse_json_response(content)

        if not isinstance(plan, dict):
            raise ValueError("Invalid execution plan returned by Ollama.")

        model_mode = str(
            plan.get("mode", "")
        ).strip().lower()

        if model_mode not in {"analytics", "sql", "hybrid"}:
            model_mode = None

        calls = plan.get("analytics_tool_calls", [])

        if not isinstance(calls, list):
            calls = []

        normalized_calls = []

        for call in calls:

            if isinstance(call, str):
                normalized_calls.append({
                    "tool": call.strip(),
                    "arguments": {}
                })
                continue

            if not isinstance(call, dict):
                continue

            function_data = call.get("function", {})

            if not isinstance(function_data, dict):
                function_data = {}

            name = (
                call.get("tool")
                or call.get("name")
                or call.get("tool_name")
                or function_data.get("name")
            )

            if not name:
                continue

            arguments = (
                call.get("arguments")
                or call.get("args")
                or call.get("parameters")
                or function_data.get("arguments")
                or {}
            )

            if isinstance(arguments, str):
                arguments = json.loads(arguments)

            if not isinstance(arguments, dict):
                raise ValueError(
                    f"Invalid arguments for Analytics tool {name}"
                )

            normalized_calls.append({
                "tool": str(name).strip(),
                "arguments": arguments
            })

        detected_analytics = self.requires_analytics(question)
        detected_sql = self.requires_sql(question)

        analytics_required = (
            detected_analytics
            or model_mode in {"analytics", "hybrid"}
            or bool(normalized_calls)
        )

        sql_required = (
            detected_sql
            or model_mode in {"sql", "hybrid"}
            or plan.get("sql_required") is True
        )

        if analytics_required and sql_required:
            mode = "hybrid"
        elif analytics_required:
            mode = "analytics"
        elif sql_required:
            mode = "sql"
        else:
            raise ValueError("Unable to determine the required workflow.")

        comprehensive = (
            self.is_comprehensive_data_quality_request(question)
        )

        available_names = {
            item["name"] for item in analytics_tools
        }

        if comprehensive:

            missing = self.ANALYTICS_TOOL_NAMES - available_names

            if missing:
                raise RuntimeError(
                    "Analytics MCP tools missing: "
                    + ", ".join(sorted(missing))
                )

            normalized_calls = [
                {"tool": name, "arguments": {}}
                for name in sorted(self.ANALYTICS_TOOL_NAMES)
            ]

        validated_calls = []
        seen = set()

        if analytics_required:

            if not normalized_calls:
                raise ValueError(
                    "Analytics is required, but no Analytics tool "
                    "calls were returned."
                )

            for call in normalized_calls:

                name = call["tool"]

                if name not in self.ANALYTICS_TOOL_NAMES:
                    raise ValueError(
                        f"Unsupported Analytics tool: {name}"
                    )

                if name not in available_names:
                    raise ValueError(
                        f"Analytics tool not discovered: {name}"
                    )

                if name not in seen:
                    seen.add(name)
                    validated_calls.append(call)

        analytics_table = None

        if analytics_required:

            requested_table = plan.get("analytics_table")

            if requested_table:
                analytics_table = (
                    self.tool_executor.resolve_semantic_table(
                        requested_table
                    )
                )
            else:
                analytics_table = table_selection["tables"][0]

            if analytics_table not in table_selection["tables"]:
                raise ValueError(
                    "Analytics table is not in selected tables."
                )

        return {
            **plan,
            "mode": mode,
            "analytics_table": analytics_table,
            "analytics_tool_calls": validated_calls,
            "analytics_required": analytics_required,
            "sql_required": sql_required,
            "comprehensive_data_quality": comprehensive,
            "reason": (
                "Workflow selected using validated question detection "
                "and Ollama planning."
            )
        }

    # ============================================================
    # ANALYTICS EXECUTION
    # ============================================================

    async def execute_analytics_plan(
        self,
        plan,
        table_selection,
        history
    ):

        results = []
        selected_table = plan.get("analytics_table")

        if not selected_table:
            raise ValueError("No Analytics table was selected.")

        if selected_table not in table_selection["tables"]:
            raise ValueError(
                "Analytics table is not part of selected tables."
            )

        for call in plan["analytics_tool_calls"]:

            tool_name = call["tool"]
            arguments = call.get("arguments", {})

            try:

                arguments = (
                    self.tool_executor.validate_analytics_arguments(
                        tool_name,
                        arguments,
                        selected_table
                    )
                )

                raw = await self.tool_executor.execute(
                    tool_name,
                    arguments,
                    self.tool_executor.tool_mapping
                )

                result = self.decode_mcp_response(raw)

                if isinstance(result, str):
                    result = self.parse_json_response(result)

                if not isinstance(result, dict):
                    raise RuntimeError(
                        f"{tool_name} returned an invalid response."
                    )

                if result.get("success") is not True:
                    raise RuntimeError(
                        f"{tool_name} failed: {result.get('error', result)}"
                    )

                self.add_history(
                    history,
                    tool_name,
                    arguments,
                    "success",
                    result
                )

                results.append({
                    "tool": tool_name,
                    "success": True,
                    "arguments": arguments,
                    "result": result
                })

            except Exception as exc:

                self.add_history(
                    history,
                    tool_name,
                    arguments,
                    "failed",
                    error=exc
                )

                results.append({
                    "tool": tool_name,
                    "success": False,
                    "arguments": arguments,
                    "error": str(exc)
                })

                print(f"Analytics tool failed: {tool_name}: {exc}")

        return results

    # ============================================================
    # ANALYTICS EXPLANATION
    # ============================================================

    async def explain_analytics_results(
        self,
        question,
        table_selection,
        analytics_results
    ):

        tool_results = {}

        for item in analytics_results:

            if item.get("success") is not True:
                continue

            result = item.get("result")

            if (
                isinstance(result, dict)
                and result.get("success") is True
            ):
                tool_results[item["tool"]] = result

        if not tool_results:
            raise RuntimeError(
                "No Analytics MCP tools completed successfully."
            )

        table_name = next(
            (
                result.get("table")
                for result in tool_results.values()
                if result.get("table")
            ),
            table_selection["tables"][0]
        )

        for tool_name, result in tool_results.items():

            returned_table = result.get("table")

            if returned_table and returned_table != table_name:
                raise RuntimeError(
                    f"Table mismatch in {tool_name}: "
                    f"{returned_table} != {table_name}"
                )

        profile = tool_results.get("profile_table")
        missing = tool_results.get("detect_missing_values")
        duplicates = tool_results.get("detect_duplicate_rows")
        quality = tool_results.get("calculate_data_quality_score")

        if profile:

            total_rows = profile.get("total_rows")
            columns = profile.get("columns", [])

            if (
                not isinstance(total_rows, int)
                or isinstance(total_rows, bool)
                or total_rows < 0
            ):
                raise RuntimeError("Invalid profile row count.")

            if not isinstance(columns, list):
                raise RuntimeError("Invalid profile columns.")

            for column in columns:

                if not isinstance(column, dict):
                    raise RuntimeError("Invalid profile column entry.")

                unique = column.get("unique_values")
                missing_count = column.get("missing_values")

                if (
                    not isinstance(unique, int)
                    or isinstance(unique, bool)
                    or not 0 <= unique <= total_rows
                ):
                    raise RuntimeError(
                        f"Invalid unique count for {column.get('name')}."
                    )

                if (
                    not isinstance(missing_count, int)
                    or isinstance(missing_count, bool)
                    or not 0 <= missing_count <= total_rows
                ):
                    raise RuntimeError(
                        f"Invalid missing count for {column.get('name')}."
                    )

        if missing and profile:

            profile_lookup = {
                item["name"]: item["missing_values"]
                for item in profile.get("columns", [])
            }

            for item in missing.get("columns", []):

                name = item.get("column")

                if name not in profile_lookup:
                    raise RuntimeError(
                        f"Unexpected missing-value column: {name}"
                    )

                if item.get("missing_count") != profile_lookup[name]:
                    raise RuntimeError(
                        f"Missing-value mismatch for {name}"
                    )

        if duplicates:

            for key in [
                "duplicate_rows",
                "duplicate_groups",
                "rows_in_duplicate_groups"
            ]:

                value = duplicates.get(key)

                if (
                    not isinstance(value, int)
                    or isinstance(value, bool)
                    or value < 0
                ):
                    raise RuntimeError(
                        f"Invalid duplicate result: {key}"
                    )

        if quality:

            score = quality.get("data_quality_score")

            if (
                not isinstance(score, (int, float))
                or isinstance(score, bool)
                or not 0 <= score <= 100
            ):
                raise RuntimeError("Invalid data quality score.")

        prompt = f"""
You are a senior data quality analyst.

USER QUESTION:
{question}

TABLE:
{table_name}

ACTUAL ANALYTICS MCP RESULTS:
{json.dumps(tool_results, default=str)}

RULES:
- Use only the supplied results.
- Never invent counts or statistics.
- Distinguish exact duplicates from business duplicates.
- Repeated country values are not necessarily duplicate customers.
- Explain the quality score methodology if available.
- State that a rule-based quality score is not a universal standard.
- Mention unavailable dimensions as limitations.
- Do not invent currency.

Write a concise Markdown report containing only relevant findings:
1. Executive Summary
2. Table Profile
3. Missing Values
4. Duplicate Analysis
5. Numeric and Categorical Findings
6. Text and Date Quality
7. Data Quality Score
8. Recommendations and Limitations
"""

        content = await self.chat(
            [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt}
            ],
            deep=True
        )

        return content or (
            "Analytics completed, but no report was returned."
        )

    # ============================================================
    # VERIFIED JOIN DISCOVERY
    # ============================================================

    def discover_join_paths(self, selected_tables):

        if not selected_tables:
            raise ValueError("No tables selected.")

        if len(selected_tables) == 1:
            return {
                "success": True,
                "anchor_table": selected_tables[0],
                "tables": selected_tables,
                "join_paths": [],
                "total_joins": 0
            }

        anchor = selected_tables[0]
        all_paths = []
        unique_conditions = set()
        all_tables = {anchor}

        for target in selected_tables[1:]:

            raw = self.tool_executor.execute_local_tool(
                "find_join_path",
                {
                    "start_table": anchor,
                    "target_table": target
                }
            )

            path_result = (
                json.loads(raw) if isinstance(raw, str) else raw
            )

            if not isinstance(path_result, dict):
                raise RuntimeError(
                    "JOIN discovery returned an invalid response."
                )

            if not path_result.get("success"):
                raise RuntimeError(
                    path_result.get(
                        "error",
                        f"No verified JOIN path from {anchor} to {target}."
                    )
                )

            for edge in path_result.get("join_path", []):

                condition = edge.get("join_condition")

                if not condition:
                    raise RuntimeError(
                        "JOIN relationship has no verified condition."
                    )

                if condition not in unique_conditions:
                    unique_conditions.add(condition)
                    all_paths.append(edge)

                if edge.get("from"):
                    all_tables.add(edge["from"])

                if edge.get("to"):
                    all_tables.add(edge["to"])

        ordered_tables = list(selected_tables)

        for table in sorted(all_tables):
            if table not in ordered_tables:
                ordered_tables.append(table)

        return {
            "success": True,
            "anchor_table": anchor,
            "tables": ordered_tables,
            "join_paths": all_paths,
            "total_joins": len(all_paths)
        }

    # ============================================================
    # COUNTRY ANALYSIS SQL
    # ============================================================

    def build_country_analysis_sql(
        self,
        semantic_model,
        join_information,
        question=""
    ):

        schema = semantic_model.get("tables", {})

        for table in self.COUNTRY_TABLES:
            if table not in schema:
                raise RuntimeError(
                    f"Required table missing: {table}"
                )

        conditions = {
            re.sub(
                r"\s+",
                "",
                str(item.get("join_condition", ""))
            ).lower()
            for item in join_information.get("join_paths", [])
        }

        required_conditions = [
            (
                "dbo.Orders.CustomerID",
                "dbo.Customers.CustomerID"
            ),
            (
                "dbo.OrderItems.OrderID",
                "dbo.Orders.OrderID"
            )
        ]

        for left, right in required_conditions:

            direct = (
                re.sub(r"\s+", "", left).lower()
                + "="
                + re.sub(r"\s+", "", right).lower()
            )

            reverse = (
                re.sub(r"\s+", "", right).lower()
                + "="
                + re.sub(r"\s+", "", left).lower()
            )

            if direct not in conditions and reverse not in conditions:
                raise RuntimeError(
                    "Required verified JOIN condition is missing: "
                    f"{left} = {right}"
                )

        requested = self.get_requested_country_metrics(question)

        if not requested:
            raise ValueError(
                "Could not identify the requested country metric. "
                "Please specify revenue, orders, customers, or units sold."
            )

        select_metrics = []

        if "TotalRevenue" in requested:
            select_metrics.append(
                "SUM(oi.Quantity * oi.UnitPrice) AS TotalRevenue"
            )

        if "TotalOrders" in requested:
            select_metrics.append(
                "COUNT(DISTINCT o.OrderID) AS TotalOrders"
            )

        if "TotalCustomers" in requested:
            select_metrics.append(
                "COUNT(DISTINCT c.CustomerID) AS TotalCustomers"
            )

        if "UnitsSold" in requested:
            select_metrics.append(
                "SUM(oi.Quantity) AS UnitsSold"
            )

        if "AverageOrderValue" in requested:
            select_metrics.append("""
                CAST(
                    SUM(oi.Quantity * oi.UnitPrice) * 1.0
                    / NULLIF(COUNT(DISTINCT o.OrderID), 0)
                    AS DECIMAL(18, 2)
                ) AS AverageOrderValue
            """)

        # Revenue contribution requires revenue internally.
        # It is displayed only if the user explicitly requests revenue.
        contribution_requested = (
            "RevenueContributionPercentage" in requested
        )

        if (
            contribution_requested
            and "TotalRevenue" not in requested
        ):
            select_metrics.append(
                "SUM(oi.Quantity * oi.UnitPrice) AS TotalRevenue"
            )

        if not select_metrics:
            raise ValueError("No supported country metric was requested.")

        question_lower = (question or "").lower()

        # Display TotalRevenue only if the user actually asked for it.
        explicit_revenue = any(
            term in question_lower
            for term in [
                "total revenue",
                "revenue by",
                "revenue per",
                "revenue for",
                "sales by",
                "total sales",
                "sales amount",
                "total amount",
                "order value"
            ]
        )

        display_metrics = []

        for metric in requested:

            if metric == "RevenueContributionPercentage":
                continue

            if metric == "TotalRevenue" and not explicit_revenue:
                continue

            if metric in {
                "TotalRevenue",
                "TotalOrders",
                "TotalCustomers",
                "UnitsSold",
                "AverageOrderValue"
            }:
                display_metrics.append(metric)

        contribution_sql = ""

        if contribution_requested:

            contribution_sql = """
                ,
                CAST(
                    TotalRevenue * 100.0
                    / NULLIF(SUM(TotalRevenue) OVER (), 0)
                    AS DECIMAL(10, 2)
                ) AS RevenueContributionPercentage
            """

            display_metrics.append(
                "RevenueContributionPercentage"
            )

        # A contribution-only query still needs TotalRevenue in the
        # CTE, but the final SELECT hides it.
        if not display_metrics:
            display_metrics = [
                "RevenueContributionPercentage"
            ]

        internal_metrics = [
            metric for metric in [
                "TotalRevenue",
                "TotalOrders",
                "TotalCustomers",
                "UnitsSold",
                "AverageOrderValue"
            ]
            if metric in requested
            or (
                metric == "TotalRevenue"
                and contribution_requested
            )
        ]

        cte_columns = ", ".join(internal_metrics)

        final_columns = ", ".join(
            ["Country"] + display_metrics
        )

        order_metric = (
            "RevenueContributionPercentage"
            if contribution_requested
            else display_metrics[-1]
        )

        if "TotalRevenue" in display_metrics:
            order_metric = "TotalRevenue"

        sql = f"""
WITH CountryMetrics AS (
    SELECT
        c.Country,
        {", ".join(select_metrics)}
    FROM dbo.Customers AS c
    LEFT JOIN dbo.Orders AS o
        ON c.CustomerID = o.CustomerID
    LEFT JOIN dbo.OrderItems AS oi
        ON o.OrderID = oi.OrderID
    WHERE
        c.Country IS NOT NULL
        AND LTRIM(RTRIM(c.Country)) <> ''
    GROUP BY
        c.Country
),
CountryResults AS (
    SELECT
        Country,
        {cte_columns}
        {contribution_sql}
    FROM CountryMetrics
)
SELECT
    {final_columns}
FROM CountryResults
ORDER BY
    {order_metric} DESC;
"""

        return sql.strip()

    def build_revenue_by_country_sql(
        self,
        semantic_model,
        join_information,
        question=""
    ):

        return self.build_country_analysis_sql(
            semantic_model,
            join_information,
            question
        )

    # ============================================================
    # SQL GENERATION
    # ============================================================

    async def generate_sql(
        self,
        question,
        semantic_model,
        table_selection,
        join_information
    ):

        if self.is_country_analysis_request(question):

            return self.build_country_analysis_sql(
                semantic_model,
                join_information,
                question
            )

        schema = semantic_model.get("tables", {})
        required_tables = {}

        for table in join_information["tables"]:

            if table not in schema:
                raise ValueError(
                    f"Table missing from semantic model: {table}"
                )

            required_tables[table] = schema[table]

        prompt = f"""
You are a senior Microsoft SQL Server database analyst.

DATABASE ENGINE:
Microsoft SQL Server.

USER QUESTION:
{question}

REQUIRED TABLES AND COLUMNS:
{json.dumps(required_tables, default=str)}

VERIFIED FOREIGN KEY JOIN PATHS:
{json.dumps(join_information, default=str)}

STRICT SQL SERVER DIALECT RULES:
1. Generate Microsoft SQL Server T-SQL only.
2. NEVER use LIMIT.
3. NEVER use MySQL, PostgreSQL or SQLite syntax.
4. For top N use SELECT TOP N.
5. For pagination use OFFSET ... FETCH NEXT.
6. Use GETDATE() for current date.
7. Use DATEADD() and DATEDIFF() for date calculations.
8. Use ISNULL() or COALESCE() for NULL handling.

BUSINESS METRIC RULES:
1. Revenue = SUM(OrderItems.Quantity * OrderItems.UnitPrice).
2. Orders = COUNT(DISTINCT Orders.OrderID).
3. Customers = COUNT(DISTINCT Customers.CustomerID).
4. Units sold = SUM(OrderItems.Quantity).
5. Average order value = revenue / distinct orders.
6. Use historical UnitPrice from OrderItems.
7. Use only metrics explicitly requested by the user.
8. Do not add revenue when the user asks only for order counts.
9. Do not add order counts when the user asks only for revenue.
10. Do not add customer counts unless requested.
11. Do not add unrelated columns or metrics.
12. Never assume currency.

SQL SAFETY:
1. Use only verified tables and columns.
2. Follow verified JOIN conditions.
3. Use explicit JOIN clauses.
4. Never invent columns or relationships.
5. Never generate INSERT, UPDATE, DELETE, DROP, ALTER,
   CREATE, TRUNCATE, EXEC or other modification statements.
6. Return one read-only SELECT statement or read-only CTE.
7. Use DISTINCT counts where joins could duplicate entities.
8. Use NULLIF to protect division.
9. Do not fabricate country, city or region values.
10. Return SQL only, without explanations or Markdown.

FINAL CHECK:
- Confirm every requested metric is present.
- Confirm no unrequested metric is included.
- Confirm SQL is valid SQL Server T-SQL.
- Confirm the query contains no LIMIT keyword.
"""

        return await self.chat(
            [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt}
            ]
        )

    # ============================================================
    # SQL EXTRACTION AND VALIDATION
    # ============================================================

    def extract_sql(self, response):

        if not response or not response.strip():
            raise ValueError("The model returned empty SQL.")

        match = re.search(
            r"```(?:sql)?\s*(.*?)```",
            response,
            re.IGNORECASE | re.DOTALL
        )

        sql = match.group(1).strip() if match else response.strip()

        sql = re.sub(
            r"^\s*```sql\s*",
            "",
            sql,
            flags=re.IGNORECASE
        )

        sql = re.sub(
            r"\s*```\s*$",
            "",
            sql
        ).strip()

        original_sql = sql
        sql = self.enforce_sql_server_syntax(sql)

        if sql != original_sql.strip().rstrip(";").rstrip():
            print(
                "\nSQL DIALECT CORRECTION:"
                "\nConverted simple LIMIT N to SQL Server TOP N."
            )

        if re.search(r"\bLIMIT\b", sql, re.IGNORECASE):
            raise ValueError(
                "SQL Server validation failed: LIMIT is not supported."
            )

        valid, message = validate_sql(sql)

        if not valid:
            raise ValueError(
                f"SQL validation failed: {message}"
            )

        return sql.rstrip(";").strip()

    # ============================================================
    # SQL ARGUMENT DISCOVERY
    # ============================================================

    def build_sql_arguments(self, generated_sql):

        _, tool_schema = self.tool_executor.get_sql_tool_schema()
        properties = tool_schema.get("properties", {})

        for name in ["query", "sql", "statement"]:

            if name in properties:
                return {name: generated_sql}

        raise RuntimeError(
            "Could not identify SQL argument in execute_sql schema."
        )

    # ============================================================
    # SQL EXECUTION
    # ============================================================

    async def execute_sql_query(self, generated_sql, history):

        arguments = self.build_sql_arguments(generated_sql)

        try:

            raw = await self.tool_executor.execute(
                "execute_sql",
                arguments,
                self.tool_executor.tool_mapping
            )

            result = self.decode_mcp_response(raw)

            if isinstance(result, str):
                result = self.parse_json_response(result)

            if not isinstance(result, dict):
                raise RuntimeError(
                    "SQL MCP returned an invalid response."
                )

            if result.get("success") is not True:
                raise RuntimeError(
                    "SQL MCP execution failed: "
                    f"{result.get('error', result)}"
                )

            if not isinstance(result.get("columns"), list):
                raise RuntimeError(
                    "SQL result does not contain a columns list."
                )

            if not isinstance(result.get("rows"), list):
                raise RuntimeError(
                    "SQL result does not contain a rows list."
                )

            self.add_history(
                history,
                "execute_sql",
                arguments,
                "success",
                result
            )

            return result

        except Exception as exc:

            self.add_history(
                history,
                "execute_sql",
                arguments,
                "failed",
                error=exc
            )

            raise

    # ============================================================
    # SQL RESULT EXPLANATION
    # ============================================================

    async def explain_results(
        self,
        question,
        sql,
        sql_result,
        join_information=None
    ):

        columns = sql_result.get("columns", [])
        rows = sql_result.get("rows", [])

        def get_number(value):

            if value is None or isinstance(value, bool):
                return None

            try:
                return float(value)
            except (ValueError, TypeError):
                return None

        normalized_rows = []

        for row in rows:

            if isinstance(row, dict):
                normalized_rows.append(row)

            elif isinstance(row, (list, tuple)):
                normalized_rows.append({
                    columns[index]: value
                    for index, value in enumerate(row)
                    if index < len(columns)
                })

        lines = [
            "# SQL Business Intelligence Report",
            "",
            "## Executive Summary",
            "",
            f"SQL execution completed successfully. {len(rows)} row(s) returned.",
            "",
            "## SQL Calculation",
            "",
            "```sql",
            sql,
            "```",
            "",
            "## Actual Results",
            ""
        ]

        if not rows:

            lines.append("The query returned no records.")

        elif columns:

            lines.append(
                "| " + " | ".join(map(str, columns)) + " |"
            )

            lines.append(
                "| " + " | ".join(["---"] * len(columns)) + " |"
            )

            for row in normalized_rows:

                values = []

                for column in columns:

                    value = row.get(column, "")
                    number = get_number(value)

                    if number is not None:

                        if (
                            str(column).lower().startswith("total")
                            or str(column).lower() in {
                                "unitssold",
                                "quantity",
                                "ordercount"
                            }
                        ) and number.is_integer():

                            value = f"{number:,.0f}"

                        else:
                            value = f"{number:,.2f}"

                    values.append(
                        str(value).replace("|", "\\|")
                    )

                lines.append(
                    "| " + " | ".join(values) + " |"
                )

        else:

            lines.append(
                "```json\n"
                + json.dumps(rows, indent=2, default=str)
                + "\n```"
            )

        # --------------------------------------------------------
        # DYNAMIC INSIGHTS
        # --------------------------------------------------------

        if normalized_rows:

            dimension_candidates = [
                "Country",
                "City",
                "CustomerName",
                "ProductName",
                "Category",
                "ProductRegion"
            ]

            dimension = next(
                (
                    name for name in dimension_candidates
                    if name in columns
                ),
                None
            )

            metric_labels = {
                "TotalRevenue": "revenue",
                "TotalOrders": "orders",
                "TotalCustomers": "customers",
                "UnitsSold": "units sold",
                "AverageOrderValue": "average order value",
                "RevenueContributionPercentage": (
                    "revenue contribution percentage"
                )
            }

            available_metrics = [
                metric for metric in metric_labels
                if metric in columns
            ]

            if available_metrics:

                lines.extend([
                    "",
                    "## Key Business Insights",
                    ""
                ])

                for metric in available_metrics:

                    valid_rows = [
                        row for row in normalized_rows
                        if get_number(row.get(metric)) is not None
                    ]

                    if not valid_rows:
                        continue

                    highest = max(
                        valid_rows,
                        key=lambda row: get_number(row[metric])
                    )

                    value = get_number(highest[metric])
                    label = metric_labels[metric]

                    if dimension and highest.get(dimension) is not None:

                        lines.append(
                            f"- Highest {label}: "
                            f"**{highest[dimension]}** "
                            f"({value:,.2f})."
                        )

                    elif len(valid_rows) == 1:

                        lines.append(
                            f"- Returned {label}: **{value:,.2f}**."
                        )

                    else:

                        lines.append(
                            f"- Highest returned {label}: "
                            f"**{value:,.2f}**."
                        )

                    if dimension and len(valid_rows) > 1:

                        lowest = min(
                            valid_rows,
                            key=lambda row: get_number(row[metric])
                        )

                        if lowest.get(dimension) is not None:

                            lines.append(
                                f"- Lowest {label}: "
                                f"**{lowest[dimension]}** "
                                f"({get_number(lowest[metric]):,.2f})."
                            )

                lines.append(
                    "- Insights describe only returned SQL records; "
                    "they do not establish the causes of differences."
                )

        lines.extend([
            "",
            "## JOIN Information",
            "",
            json.dumps(
                join_information or {},
                indent=2,
                default=str
            ),
            "",
            "## Assumptions and Limitations",
            "",
            "- Findings are based only on the rows returned by SQL Server.",
            "- Revenue uses Quantity multiplied by UnitPrice.",
            "- Order counts use distinct OrderID values when requested.",
            "- Customer counts use distinct CustomerID values when requested.",
            "- No currency has been assumed.",
            "- All order statuses are included unless the query filters them."
        ])

        return "\n".join(lines)

    # ============================================================
    # HYBRID EXPLANATION
    # ============================================================

    async def explain_hybrid_results(
        self,
        question,
        analytics_answer,
        sql_answer,
        analytics_results,
        sql_result
    ):

        return (
            "# Unified Database Analysis Report\n\n"
            "## 1. Data Quality Findings\n\n"
            + str(analytics_answer)
            + "\n\n"
            "## 2. SQL Business Intelligence Findings\n\n"
            + str(sql_answer)
            + "\n\n"
            "## 3. Combined Interpretation\n\n"
            "The Analytics findings describe the quality of the "
            "selected dataset. The SQL findings describe the business "
            "results returned by the database. These are separate "
            "measurements and should be interpreted together without "
            "assuming that data-quality patterns automatically explain "
            "business performance.\n\n"
            "## 4. Limitations\n\n"
            "- Only successfully executed MCP results are included.\n"
            "- SQL findings depend on the executed query and its filters.\n"
            "- No currency or unverified business assumptions are added."
        )

    # ============================================================
    # EXECUTION SUMMARY
    # ============================================================

    @classmethod
    def get_execution_summary(cls, history):

        analytics = [
            item for item in history
            if item.get("tool") in cls.ANALYTICS_TOOL_NAMES
        ]

        successful_analytics = [
            item for item in analytics
            if item.get("status") == "success"
        ]

        failed_analytics = [
            item for item in analytics
            if item.get("status") == "failed"
        ]

        sql_calls = [
            item for item in history
            if item.get("tool") == "execute_sql"
        ]

        successful_sql = [
            item for item in sql_calls
            if item.get("status") == "success"
        ]

        failed_sql = [
            item for item in sql_calls
            if item.get("status") == "failed"
        ]

        return {
            "total_tool_calls": len(history),
            "successful_calls": sum(
                item.get("status") == "success"
                for item in history
            ),
            "failed_calls": sum(
                item.get("status") == "failed"
                for item in history
            ),
            "analytics_execution_attempts": len(analytics),
            "successful_analytics_calls": len(successful_analytics),
            "failed_analytics_calls": len(failed_analytics),
            "distinct_analytics_tools": len({
                item["tool"] for item in successful_analytics
            }),
            "sql_execution_attempts": len(sql_calls),
            "successful_sql_calls": len(successful_sql),
            "failed_sql_calls": len(failed_sql),
        }

    @classmethod
    def print_execution_summary(cls, history):

        summary = cls.get_execution_summary(history)

        print("\n" + "=" * 60)
        print("                EXECUTION SUMMARY")
        print("=" * 60)

        for key, value in summary.items():
            print(f"{key.replace('_', ' ').title()}: {value}")

        print("=" * 60)

        return summary

    # ============================================================
    # MAIN AGENT
    # ============================================================

    async def ask(self, question):

        if not question or not question.strip():

            return {
                "success": False,
                "mode": None,
                "answer": "Please provide a question.",
                "tool_history": [],
                "analytics_executed": False,
                "analytics_complete": False,
                "sql_executed": False,
                "sql_complete": False,
                "model": self.model
            }

        started = time.perf_counter()

        timings = {}
        history = []
        analytics_results = []

        generated_sql = None
        sql_result = None

        analytics_answer = None
        sql_answer = None

        selection = None
        join_information = None
        plan = None

        analytics_executed = False
        analytics_complete = False

        sql_executed = False
        sql_complete = False
        sql_explanation_complete = False

        analytics_error = None
        sql_error = None
        sql_explanation_error = None

        connected = False

        try:

            # 1. MCP CONNECTION AND DISCOVERY

            stage = time.perf_counter()

            await self.tool_executor.connect()
            connected = True

            await self.tool_executor.discover_tools()

            semantic_model = self.tool_executor.semantic_model

            if not isinstance(semantic_model, dict):
                raise RuntimeError(
                    "Semantic model was not initialized."
                )

            self.add_history(
                history,
                "get_semantic_model",
                {},
                "success",
                semantic_model
            )

            timings["mcp_connect_and_discovery"] = self.elapsed(stage)

            # 2. TABLE SELECTION

            stage = time.perf_counter()

            selection = await self.identify_relevant_tables(
                question,
                semantic_model
            )

            self.add_history(
                history,
                "identify_relevant_tables",
                {"question": question},
                "success",
                selection
            )

            timings["table_selection"] = self.elapsed(stage)

            # 3. ANALYTICS TOOL SCHEMAS

            analytics_tools = (
                self.tool_executor.get_analytics_tool_schemas()
            )

            # 4. EXECUTION PLANNING

            stage = time.perf_counter()

            plan = await self.plan_analysis(
                question,
                semantic_model,
                selection,
                analytics_tools
            )

            self.add_history(
                history,
                "plan_analysis",
                {"question": question},
                "success",
                plan
            )

            timings["planning"] = self.elapsed(stage)

            analytics_required = (
                plan.get("analytics_required") is True
            )

            sql_required = (
                plan.get("sql_required") is True
            )

            # 5. ANALYTICS WORKFLOW

            if analytics_required:

                stage = time.perf_counter()

                try:

                    analytics_results = (
                        await self.execute_analytics_plan(
                            plan,
                            selection,
                            history
                        )
                    )

                    successful_tools = {
                        item["tool"]
                        for item in analytics_results
                        if item.get("success") is True
                    }

                    expected_tools = {
                        item["tool"]
                        for item in plan.get(
                            "analytics_tool_calls", []
                        )
                    }

                    analytics_executed = bool(successful_tools)

                    analytics_complete = (
                        bool(expected_tools)
                        and expected_tools.issubset(successful_tools)
                    )

                    if analytics_executed:

                        try:

                            analytics_answer = (
                                await self.explain_analytics_results(
                                    question,
                                    {
                                        "tables": [
                                            plan["analytics_table"]
                                        ]
                                    },
                                    analytics_results
                                )
                            )

                        except Exception as exc:

                            analytics_error = (
                                "Analytics explanation failed: "
                                f"{type(exc).__name__}: {exc}"
                            )

                    if not analytics_complete:

                        missing_tools = (
                            expected_tools - successful_tools
                        )

                        analytics_error = (
                            "Analytics workflow incomplete. "
                            "Unsuccessful tools: "
                            + ", ".join(sorted(missing_tools))
                        )

                except Exception as exc:

                    analytics_error = (
                        f"{type(exc).__name__}: {exc}"
                    )

                timings["analytics_workflow"] = self.elapsed(stage)

            # 6. SQL WORKFLOW

            if sql_required:

                stage = time.perf_counter()

                try:

                    # Discover verified JOIN paths.
                    step = time.perf_counter()

                    join_information = self.discover_join_paths(
                        selection["tables"]
                    )

                    self.add_history(
                        history,
                        "discover_join_paths",
                        {"tables": selection["tables"]},
                        "success",
                        join_information
                    )

                    timings["join_discovery"] = self.elapsed(step)

                    # Generate SQL.
                    step = time.perf_counter()

                    generated_response = await self.generate_sql(
                        question,
                        semantic_model,
                        selection,
                        join_information
                    )

                    self.add_history(
                        history,
                        "generate_sql",
                        {"question": question},
                        "success",
                        {"response": generated_response}
                    )

                    timings["sql_generation"] = self.elapsed(step)

                    # Validate SQL.
                    step = time.perf_counter()

                    generated_sql = self.extract_sql(
                        generated_response
                    )

                    self.add_history(
                        history,
                        "validate_sql",
                        {"sql": generated_sql},
                        "success",
                        {
                            "valid": True,
                            "message": (
                                "SQL passed project validation "
                                "and SQL Server dialect enforcement."
                            )
                        }
                    )

                    timings["sql_validation"] = self.elapsed(step)

                    # Execute SQL.
                    step = time.perf_counter()

                    sql_result = await self.execute_sql_query(
                        generated_sql,
                        history
                    )

                    sql_executed = True
                    sql_complete = True

                    timings["sql_execution"] = self.elapsed(step)

                    # Explain SQL results.
                    step = time.perf_counter()

                    try:

                        sql_answer = await self.explain_results(
                            question,
                            generated_sql,
                            sql_result,
                            join_information
                        )

                        sql_explanation_complete = True

                    except Exception as exc:

                        sql_explanation_error = (
                            f"{type(exc).__name__}: {exc}"
                        )

                        sql_answer = (
                            "SQL executed successfully, but result "
                            "formatting failed.\n\n"
                            + json.dumps(
                                sql_result,
                                indent=2,
                                default=str
                            )
                        )

                    timings["sql_explanation"] = self.elapsed(step)

                except Exception as exc:

                    sql_error = (
                        f"{type(exc).__name__}: {exc}"
                    )

                timings["sql_workflow"] = self.elapsed(stage)

            # 7. FINAL ANSWER

            mode = plan["mode"]

            if mode == "analytics":

                if analytics_complete:
                    answer = analytics_answer or (
                        "Analytics completed, but no report was generated."
                    )
                else:
                    answer = (
                        "# Analytics Execution Incomplete\n\n"
                        + str(analytics_error)
                    )

            elif mode == "sql":

                if sql_executed:
                    answer = sql_answer or json.dumps(
                        sql_result,
                        indent=2,
                        default=str
                    )
                else:
                    answer = (
                        "# SQL Execution Failed\n\n"
                        + str(sql_error)
                    )

            elif mode == "hybrid":

                if analytics_complete and sql_executed:

                    answer = await self.explain_hybrid_results(
                        question,
                        analytics_answer or "Analytics completed.",
                        sql_answer or "SQL completed.",
                        analytics_results,
                        sql_result
                    )

                else:

                    sections = ["# Partial Hybrid Analysis"]

                    sections.append(
                        "## Analytics Findings\n\n"
                        + (
                            str(analytics_answer)
                            if analytics_complete
                            else str(analytics_error)
                        )
                    )

                    sections.append(
                        "## SQL Findings\n\n"
                        + (
                            str(sql_answer)
                            if sql_executed
                            else str(sql_error)
                        )
                    )

                    answer = "\n\n".join(sections)

            else:
                raise RuntimeError(
                    f"Unsupported execution mode: {mode}"
                )

            # 8. FINAL VERIFICATION

            if mode == "hybrid":
                overall_success = (
                    analytics_complete and sql_executed
                )
            elif mode == "analytics":
                overall_success = analytics_complete
            else:
                overall_success = sql_executed

            timings["total_execution"] = self.elapsed(started)

            execution_summary = (
                self.print_execution_summary(history)
            )

            print("\n========== PERFORMANCE TIMINGS ==========")

            for key, value in timings.items():
                print(f"{key}: {value} seconds")

            print("=========================================")

            # 9. STRUCTURED BACKEND RESPONSE

            return {
                "success": overall_success,
                "mode": mode,
                "reason": plan.get("reason", ""),
                "answer": answer,

                "analytics_executed": analytics_executed,
                "analytics_complete": analytics_complete,
                "analytics_error": analytics_error,
                "analytics_results": analytics_results,
                "analytics_answer": analytics_answer,

                "sql_executed": sql_executed,
                "sql_complete": sql_complete,
                "sql_explanation_complete": sql_explanation_complete,
                "sql_error": sql_error,
                "sql_explanation_error": sql_explanation_error,
                "sql": generated_sql,
                "sql_result": sql_result,
                "sql_answer": sql_answer,

                "selected_tables": selection["tables"],
                "analytics_table": plan.get("analytics_table"),
                "join_information": join_information,
                "execution_plan": plan,

                "tool_history": history,
                "execution_summary": execution_summary,

                "timings": timings,
                "total_execution_seconds": timings["total_execution"],

                "model": self.model
            }

        except Exception as exc:

            timings["total_execution"] = self.elapsed(started)

            print(
                f"\nANALYSIS ERROR: {type(exc).__name__}: {exc}"
            )

            execution_summary = (
                self.print_execution_summary(history)
            )

            return {
                "success": False,

                "mode": (
                    plan.get("mode")
                    if isinstance(plan, dict)
                    else None
                ),

                "answer": (
                    f"Analysis failed: "
                    f"{type(exc).__name__}: {exc}"
                ),

                "analytics_executed": analytics_executed,
                "analytics_complete": analytics_complete,
                "analytics_error": analytics_error,
                "analytics_results": analytics_results,
                "analytics_answer": analytics_answer,

                "sql_executed": sql_executed,
                "sql_complete": sql_complete,
                "sql_explanation_complete": sql_explanation_complete,
                "sql_error": sql_error,
                "sql_explanation_error": sql_explanation_error,
                "sql": generated_sql,
                "sql_result": sql_result,
                "sql_answer": sql_answer,

                "selected_tables": (
                    selection.get("tables", [])
                    if isinstance(selection, dict)
                    else []
                ),

                "join_information": join_information,
                "execution_plan": plan,

                "tool_history": history,
                "execution_summary": execution_summary,

                "timings": timings,
                "total_execution_seconds": timings["total_execution"],

                "model": self.model
            }

        finally:

            if connected:

                try:
                    await self.tool_executor.disconnect()
                    print("\nMCP connections closed.")

                except Exception as exc:
                    print(
                        "\nMCP DISCONNECT WARNING:",
                        str(exc)
                    )
