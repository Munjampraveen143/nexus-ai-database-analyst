
import asyncio
import json
import os
import sys

# ============================================================
# PROJECT PATH
# ============================================================

PROJECT_ROOT = os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))
)

if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)


# ============================================================
# PROJECT IMPORTS
# ============================================================

from agents.ollama_agent import DatabaseAnalystAgent
from reports import generate_reports


# ============================================================
# ANALYTICS MCP TOOL REGISTRY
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


# ============================================================
# HELPER FUNCTIONS
# ============================================================

def print_json(data):

    print(
        json.dumps(
            data,
            indent=4,
            default=str,
            ensure_ascii=False
        )
    )


def print_section(title):

    print("\n" + "=" * 65)
    print(title.center(65))
    print("=" * 65)


def get_tool_status(item):

    status = str(
        item.get("status", "unknown")
    ).strip().lower()

    if status in {"error", "exception"}:
        return "failed"

    return status


def is_successful_call(item):

    if get_tool_status(item) != "success":
        return False

    result = item.get("result")

    if isinstance(result, dict):

        if result.get("success") is False:
            return False

    return True


def get_result_payload(item):

    result = item.get("result")

    if isinstance(result, dict):
        return result

    return {}


def verify_sql_result(sql_calls):

    """
    Verify that SQL MCP actually executed successfully
    and returned structured columns and rows.
    """

    for item in sql_calls:

        if not is_successful_call(item):
            continue

        result = get_result_payload(item)

        columns = result.get("columns")
        rows = result.get("rows")

        if (
            result.get("success") is True
            and isinstance(columns, list)
            and isinstance(rows, list)
            and len(columns) > 0
        ):

            return {
                "success": True,
                "columns": columns,
                "rows": rows,
                "row_count": result.get(
                    "row_count",
                    len(rows)
                ),
                "tool": item.get("tool")
            }

    return {
        "success": False,
        "columns": [],
        "rows": [],
        "row_count": 0,
        "tool": None
    }


def verify_analytics_tools(analytics_calls):

    """
    Verify all ten distinct Analytics MCP tools.

    A tool is considered successful only if every recorded
    attempt for that tool succeeded.
    """

    verification = {}

    for tool_name in sorted(ANALYTICS_TOOL_NAMES):

        matching_calls = [
            item
            for item in analytics_calls
            if item.get("tool") == tool_name
        ]

        successful_calls = [
            item
            for item in matching_calls
            if is_successful_call(item)
        ]

        failed_calls = [
            item
            for item in matching_calls
            if not is_successful_call(item)
        ]

        if not matching_calls:

            status = "NOT EXECUTED"

        elif (
            len(successful_calls) == len(matching_calls)
            and len(failed_calls) == 0
        ):

            status = "SUCCESS"

        else:

            status = "FAILED"

        verification[tool_name] = {
            "attempts": len(matching_calls),
            "successful": len(successful_calls),
            "failed": len(failed_calls),
            "status": status
        }

    all_successful = all(
        details["status"] == "SUCCESS"
        for details in verification.values()
    )

    return verification, all_successful


def verify_report_files(report_info):

    """
    Verify report generation and confirm that both files
    exist at their returned paths.
    """

    if not isinstance(report_info, dict):
        return False

    if not report_info.get("success"):
        return False

    excel_path = report_info.get("excel_path")
    pdf_path = report_info.get("pdf_path")

    excel_exists = (
        isinstance(excel_path, str)
        and os.path.isfile(excel_path)
    )

    pdf_exists = (
        isinstance(pdf_path, str)
        and os.path.isfile(pdf_path)
    )

    return excel_exists and pdf_exists


# ============================================================
# MAIN TEST FUNCTION
# ============================================================

async def main():

    print_section("AI DATABASE ANALYST")

    question = """
    Perform a comprehensive business and data quality analysis.

PART 1: ANALYTICS

Analyze the Customers table.

Execute all ten available Analytics MCP tools.

Identify:
1. Total records.
2. Missing values.
3. Unique values.
4. Exact duplicate records.
5. Business duplicates.
6. Categorical insights.
7. Numeric statistics and outliers.
8. Text quality issues.
9. Date quality issues.
10. Overall data quality score.

PART 2: SQL BUSINESS ANALYSIS

Calculate total revenue generated by each customer country.

Discover the semantic model.
Identify Customers, Orders and OrderItems.
Find verified JOIN paths.

Generate and execute SQL through MCP.
Calculate revenue using Quantity * UnitPrice.
Group by customer country.
Sort revenue in descending order.

PART 3: COMBINED BUSINESS REPORT

Combine Analytics and SQL findings.

Provide:
- Executive summary.
- Data quality findings.
- Revenue by country.
- Business insights.
- Recommendations based on actual results.
- Limitations.

You MUST execute all ten Analytics MCP tools.
You MUST execute SQL through MCP.
Use actual database results only.
Do not invent results.
    """

    agent = DatabaseAnalystAgent()

    result = None
    history = []

    analytics_verification = {}
    all_analytics_successful = False

    sql_verification = {
        "success": False,
        "columns": [],
        "rows": [],
        "row_count": 0,
        "tool": None
    }

    report_info = {}
    reports_successful = False

    try:

        # ----------------------------------------------------
        # EXECUTE AGENT
        # ----------------------------------------------------

        print("\nQUESTION:")
        print(question)

        print("\nStarting AI analysis...")
        print("-" * 65)

        result = await agent.ask(question)

        if not isinstance(result, dict):

            print("\nERROR: Agent returned an unexpected response.")

            print(repr(result))

            return

        # ----------------------------------------------------
        # AI ANSWER
        # ----------------------------------------------------

        print_section("AI ANSWER")

        print(
            result.get(
                "answer",
                "No answer generated."
            )
        )

        mode = result.get("mode", "unknown")

        print("\nAnalysis mode:", mode)

        # ----------------------------------------------------
        # TOOL EXECUTION HISTORY
        # ----------------------------------------------------

        history = result.get("tool_history", [])

        if not isinstance(history, list):
            history = []

        print_section("TOOL EXECUTION HISTORY")

        if not history:
            print("No tools were executed.")

        for index, item in enumerate(history, start=1):

            print(f"\nTool #{index}")
            print("-" * 40)

            print(
                "Tool:",
                item.get("tool", "Unknown")
            )

            print(
                "Status:",
                item.get("status", "Unknown")
            )

            if item.get("arguments") is not None:

                print("\nArguments:")
                print_json(item["arguments"])

            if item.get("error"):

                print("\nError:")
                print(item["error"])

            if item.get("result") is not None:

                print("\nResult:")
                print_json(item["result"])

        # ----------------------------------------------------
        # GENERAL EXECUTION COUNTS
        # ----------------------------------------------------

        successful = sum(
            1
            for item in history
            if is_successful_call(item)
        )

        failed = len(history) - successful

        # ----------------------------------------------------
        # ANALYTICS MCP VERIFICATION
        # ----------------------------------------------------

        analytics_calls = [
            item
            for item in history
            if item.get("tool") in ANALYTICS_TOOL_NAMES
        ]

        (
            analytics_verification,
            all_analytics_successful
        ) = verify_analytics_tools(analytics_calls)

        executed_tools = sum(
            1
            for details in analytics_verification.values()
            if details["attempts"] > 0
        )

        fully_successful_tools = sum(
            1
            for details in analytics_verification.values()
            if details["status"] == "SUCCESS"
        )

        # ----------------------------------------------------
        # SQL MCP VERIFICATION
        # ----------------------------------------------------

        sql_calls = [
            item
            for item in history
            if item.get("tool") == "execute_sql"
        ]

        sql_verification = verify_sql_result(sql_calls)

        # ----------------------------------------------------
        # EXECUTION SUMMARY
        # ----------------------------------------------------

        print_section("EXECUTION SUMMARY")

        print("Analysis mode:", mode)

        print("\nGENERAL EXECUTION")
        print("-" * 40)

        print("Total tool calls:", len(history))
        print("Successful calls:", successful)
        print("Failed calls:", failed)

        print("\nANALYTICS MCP EXECUTION")
        print("-" * 40)

        print(
            "Analytics execution attempts:",
            len(analytics_calls)
        )

        print(
            "Distinct Analytics tools executed:",
            executed_tools,
            "/",
            len(ANALYTICS_TOOL_NAMES)
        )

        print(
            "Successfully verified Analytics tools:",
            fully_successful_tools
        )

        print(
            "All Analytics tools successful:",
            all_analytics_successful
        )

        print("\nSQL MCP EXECUTION")
        print("-" * 40)

        print("SQL execution attempts:", len(sql_calls))

        print(
            "SQL execution verified:",
            sql_verification["success"]
        )

        if sql_verification["success"]:

            print(
                "SQL returned rows:",
                sql_verification["row_count"]
            )

            print(
                "SQL columns:",
                sql_verification["columns"]
            )

        # ----------------------------------------------------
        # INDIVIDUAL ANALYTICS TOOL VERIFICATION
        # ----------------------------------------------------

        print_section("ANALYTICS TOOL VERIFICATION")

        for tool_name, details in analytics_verification.items():

            print(f"\nTool: {tool_name}")

            print("Attempts:", details["attempts"])
            print("Successful:", details["successful"])
            print("Failed:", details["failed"])
            print("Status:", details["status"])

        # ----------------------------------------------------
        # MISSING TOOL CHECK
        # ----------------------------------------------------

        print_section("MISSING TOOL EXECUTION CHECK")

        missing_tools = [
            name
            for name, details in analytics_verification.items()
            if details["status"] == "NOT EXECUTED"
        ]

        if not missing_tools:

            print("All ten Analytics MCP tools were executed.")

        else:

            print("Missing Analytics MCP tools:")

            for tool_name in missing_tools:
                print("-", tool_name)

        # ----------------------------------------------------
        # SQL RESULT PREVIEW
        # ----------------------------------------------------

        print_section("SQL RESULT VERIFICATION")

        if sql_verification["success"]:

            print("SQL MCP execution verified successfully.")

            print("\nColumns:")
            print_json(sql_verification["columns"])

            print("\nRows:")
            print_json(sql_verification["rows"])

        else:

            print(
                "SQL execution could not be verified "
                "from the tool history."
            )

        # ----------------------------------------------------
        # REPORT GENERATION
        # ----------------------------------------------------

        print_section("GENERATING EXCEL AND PDF REPORTS")

        try:

            report_info = generate_reports(result)

            reports_successful = verify_report_files(
                report_info
            )

            if reports_successful:

                print("\nREPORT GENERATION SUCCESSFUL")
                print("-" * 40)

                print(
                    "Analytics tools included:",
                    report_info.get(
                        "analytics_tools_included",
                        "Unknown"
                    ),
                    "/",
                    report_info.get(
                        "analytics_tools_available",
                        "Unknown"
                    )
                )

                print("\nEXCEL REPORT")
                print(report_info["excel_path"])

                print("\nPDF REPORT")
                print(report_info["pdf_path"])

                print("\nBoth report files exist.")

            else:

                print("\nREPORT GENERATION NOT VERIFIED.")

                print_json(report_info)

        except Exception as report_error:

            reports_successful = False

            print("\nREPORT GENERATION FAILED")

            print(
                type(report_error).__name__,
                ":",
                str(report_error)
            )

            print(
                "\nAnalysis results are still available above."
            )

        # ----------------------------------------------------
        # FINAL WORKFLOW VERIFICATION
        # ----------------------------------------------------

        print_section("FINAL STATUS")

        if mode == "analytics":

            if all_analytics_successful:

                print(
                    "ALL 10 ANALYTICS MCP TOOLS "
                    "EXECUTED SUCCESSFULLY."
                )

                print(
                    "ANALYTICS VERIFICATION PASSED."
                )

            else:

                print(
                    "ANALYTICS VERIFICATION FAILED."
                )

        elif mode == "sql":

            if sql_verification["success"]:

                print("SQL MCP EXECUTION VERIFIED.")

            else:

                print("SQL MCP EXECUTION NOT VERIFIED.")

        elif mode == "hybrid":

            print("\nHYBRID WORKFLOW CHECKLIST")
            print("-" * 40)

            print(
                "[{}] All 10 Analytics MCP tools succeeded".format(
                    "PASS" if all_analytics_successful else "FAIL"
                )
            )

            print(
                "[{}] SQL MCP execution succeeded".format(
                    "PASS" if sql_verification["success"] else "FAIL"
                )
            )

            print(
                "[{}] SQL returned structured results".format(
                    "PASS"
                    if (
                        sql_verification["success"]
                        and len(sql_verification["rows"]) > 0
                    )
                    else "FAIL"
                )
            )

            print(
                "[{}] Excel report generated".format(
                    "PASS"
                    if (
                        reports_successful
                        and os.path.isfile(report_info["excel_path"])
                    )
                    else "FAIL"
                )
            )

            print(
                "[{}] PDF report generated".format(
                    "PASS"
                    if (
                        reports_successful
                        and os.path.isfile(report_info["pdf_path"])
                    )
                    else "FAIL"
                )
            )

        # ----------------------------------------------------
        # FINAL SUCCESS DECISION
        # ----------------------------------------------------

        if mode == "hybrid":

            hybrid_success = (
                all_analytics_successful
                and sql_verification["success"]
                and len(sql_verification["rows"]) > 0
                and reports_successful
            )

            if hybrid_success:

                print("\n" + "=" * 65)

                print(
                    "ANALYSIS COMPLETED SUCCESSFULLY".center(65)
                )

                print(
                    "All Analytics tools, SQL execution, "
                    "and reports verified.".center(65)
                )

                print("=" * 65)

            else:

                print("\n" + "=" * 65)

                print(
                    "HYBRID ANALYSIS INCOMPLETE".center(65)
                )

                print(
                    "One or more verification checks failed.".center(65)
                )

                print("=" * 65)

        elif mode == "analytics":

            if all_analytics_successful:

                print("\nANALYTICS COMPLETED SUCCESSFULLY")

            else:

                print("\nANALYTICS ANALYSIS INCOMPLETE")

        elif mode == "sql":

            if sql_verification["success"]:

                print("\nSQL ANALYSIS COMPLETED SUCCESSFULLY")

            else:

                print("\nSQL ANALYSIS INCOMPLETE")

        else:

            print("\nUNKNOWN ANALYSIS MODE.")
            print("Final verification is unavailable.")

        print("\nTest completed.")

    except Exception as exc:

        print_section("TEST FAILED")

        print(
            type(exc).__name__,
            ":",
            str(exc)
        )

    finally:

        print("\n========== TEST RUN FINISHED ==========")


# ============================================================
# APPLICATION ENTRY POINT
# ============================================================

if __name__ == "__main__":

    asyncio.run(main())
