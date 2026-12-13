
import json
import re
from datetime import datetime
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    LongTable,
    TableStyle,
    PageBreak,
)


ANALYTICS_TOOLS = [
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
]

OUTPUT_DIR = Path("generated_reports")

SHEET_TITLES = {
    "profile_table": "Column Profile",
    "detect_missing_values": "Missing Values",
    "detect_duplicate_rows": "Exact Duplicates",
    "get_descriptive_statistics": "Descriptive Stats",
    "detect_business_duplicates": "Business Duplicates",
    "analyze_categorical_columns": "Categorical Analysis",
    "analyze_numeric_columns": "Numeric Analysis",
    "analyze_text_quality": "Text Quality",
    "analyze_date_columns": "Date Quality",
    "calculate_data_quality_score": "Quality Score",
}

PDF_CELL_CHUNK_SIZE = 1200


# ============================================================
# COMMON HELPERS
# ============================================================

def decode_result(value):
    if isinstance(value, (dict, list)):
        return value

    if isinstance(value, str):
        try:
            return json.loads(value)
        except (json.JSONDecodeError, TypeError):
            return {"message": value}

    if value is None:
        return {}

    return {"value": str(value)}


def normalize_tool_result(value):
    value = decode_result(value)

    if isinstance(value, dict) and isinstance(
        value.get("content"), list
    ):
        extracted = []

        for item in value["content"]:
            if isinstance(item, dict):
                text_value = item.get("text")

                if text_value:
                    extracted.append(decode_result(text_value))
            else:
                extracted.append(str(item))

        if len(extracted) == 1:
            return extracted[0]

        if extracted:
            return extracted

    return value


def safe_sheet_name(name):
    name = re.sub(r"[\[\]:*?/\\]", "_", str(name))
    return name[:31] or "Results"


def flatten_data(data, prefix=""):
    rows = []

    if isinstance(data, dict):
        for key, value in data.items():
            path = f"{prefix}.{key}" if prefix else str(key)

            if isinstance(value, dict):
                rows.extend(flatten_data(value, path))

            elif isinstance(value, list):
                if value and all(
                    isinstance(item, dict) for item in value
                ):
                    for index, item in enumerate(value):
                        rows.extend(
                            flatten_data(
                                item,
                                f"{path}[{index}]"
                            )
                        )
                else:
                    rows.append((
                        path,
                        json.dumps(value, default=str)
                    ))

            else:
                rows.append((path, str(value)))

    elif isinstance(data, list):
        for index, item in enumerate(data):
            rows.extend(
                flatten_data(item, f"{prefix}[{index}]")
            )

    else:
        rows.append((prefix or "Value", str(data)))

    return rows


def get_history(agent_result):
    history = agent_result.get("tool_history", [])

    if not isinstance(history, list):
        return []

    return history


def get_tool_name(entry):
    return (
        entry.get("tool")
        or entry.get("tool_name")
        or entry.get("name")
        or "unknown_tool"
    )


def get_tool_status(entry):
    status = str(entry.get("status", "")).lower()

    if status in {
        "success", "successful", "completed", "ok"
    }:
        return "SUCCESS"

    if status in {"failed", "failure", "error"}:
        return "FAILED"

    if entry.get("error"):
        return "FAILED"

    if entry.get("result") is not None:
        return "SUCCESS"

    return "UNKNOWN"


def get_tool_result(entry):
    return normalize_tool_result(entry.get("result"))


def get_analytics_results(history):
    results = {}

    for entry in history:
        name = get_tool_name(entry)

        if name not in ANALYTICS_TOOLS:
            continue

        if get_tool_status(entry) != "SUCCESS":
            continue

        results[name] = get_tool_result(entry)

    return results


def find_numeric_values(data, matching_names):
    found = []

    def walk(value):
        if isinstance(value, dict):
            for key, child in value.items():
                key_lower = str(key).lower()

                if any(
                    name in key_lower
                    for name in matching_names
                ):
                    try:
                        found.append(float(child))
                    except (ValueError, TypeError):
                        pass

                walk(child)

        elif isinstance(value, list):
            for child in value:
                walk(child)

    walk(data)
    return found


def recommendations_from_results(results):
    recommendations = []

    missing = find_numeric_values(
        results,
        ["missing_count", "missing_values", "null_count"]
    )

    duplicates = find_numeric_values(
        results,
        [
            "duplicate_rows",
            "duplicate_records",
            "duplicate_count"
        ]
    )

    whitespace = find_numeric_values(
        results,
        [
            "leading_trailing_whitespace",
            "whitespace_count"
        ]
    )

    future_dates = find_numeric_values(
        results,
        ["future_values", "future_dates"]
    )

    outliers = find_numeric_values(
        results,
        ["outlier_count"]
    )

    if any(value > 0 for value in missing):
        recommendations.append(
            "Review columns containing missing values. "
            "Choose an appropriate correction strategy before analysis."
        )

    if any(value > 0 for value in duplicates):
        recommendations.append(
            "Investigate exact or business-key duplicate records. "
            "Confirm business rules before removing records."
        )

    if any(value > 0 for value in whitespace):
        recommendations.append(
            "Normalize text fields by trimming leading and trailing spaces."
        )

    if any(value > 0 for value in future_dates):
        recommendations.append(
            "Validate future-dated records against business date rules."
        )

    if any(value > 0 for value in outliers):
        recommendations.append(
            "Investigate numeric outliers before deciding whether "
            "they are valid business values."
        )

    if not recommendations:
        recommendations.append(
            "No corrective action was indicated by the reported checks. "
            "Continue regular data-quality monitoring."
        )

    return recommendations


def create_timestamp():
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def get_sql_history(history):
    for entry in reversed(history):
        if get_tool_name(entry) == "execute_sql":
            if get_tool_status(entry) == "SUCCESS":
                return get_tool_result(entry)

    return None


def get_sql_result(agent_result, history):
    result = agent_result.get("sql_result")

    if isinstance(result, dict):
        return result

    return get_sql_history(history)


def split_long_text(value, max_length=PDF_CELL_CHUNK_SIZE):
    value = str(value)

    if len(value) <= max_length:
        return [value]

    chunks = []
    remaining = value

    while remaining:
        split_at = min(max_length, len(remaining))

        # Prefer splitting at a whitespace boundary.
        if split_at < len(remaining):
            boundary = remaining.rfind(" ", 0, split_at)

            if boundary > max_length // 2:
                split_at = boundary

        chunks.append(remaining[:split_at])
        remaining = remaining[split_at:].lstrip()

    return chunks


def create_timestamped_paths(output_dir):
    timestamp = create_timestamp()

    return (
        output_dir / f"database_analysis_{timestamp}.xlsx",
        output_dir / f"database_analysis_{timestamp}.pdf"
    )


# ============================================================
# EXCEL REPORT
# ============================================================

def style_worksheet(ws):
    header_fill = PatternFill(
        "solid",
        fgColor="1F4E78"
    )

    for cell in ws[1]:
        cell.font = Font(
            bold=True,
            color="FFFFFF"
        )
        cell.fill = header_fill
        cell.alignment = Alignment(
            horizontal="center",
            vertical="center",
            wrap_text=True
        )

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions

    for column in ws.columns:
        max_length = 0
        column_letter = get_column_letter(
            column[0].column
        )

        for cell in column:
            cell.alignment = Alignment(
                vertical="top",
                wrap_text=True
            )

            max_length = max(
                max_length,
                len(str(cell.value or ""))
            )

        ws.column_dimensions[column_letter].width = min(
            max(max_length + 3, 15),
            55
        )


def write_key_value_sheet(workbook, title, data):
    ws = workbook.create_sheet(
        safe_sheet_name(title)
    )

    ws.append(["Field", "Value"])

    for key, value in flatten_data(data):
        ws.append([key, value])

    style_worksheet(ws)
    return ws


def write_sql_result_sheet(workbook, sql_result):
    ws = workbook.create_sheet("SQL Results")

    ws.append(["SQL EXECUTION RESULTS"])

    if not isinstance(sql_result, dict):
        ws.append(["Status", "No SQL result available"])
        style_worksheet(ws)
        return ws

    columns = sql_result.get("columns", [])
    rows = sql_result.get("rows", [])

    if not isinstance(columns, list):
        columns = []

    if not isinstance(rows, list):
        rows = []

    ws.append(["Rows Returned", len(rows)])

    if columns:
        ws.append([])
        ws.append(columns)

        for row in rows:
            if isinstance(row, dict):
                ws.append([
                    row.get(column, "")
                    for column in columns
                ])

            elif isinstance(row, (list, tuple)):
                ws.append(list(row))

            else:
                ws.append([str(row)])

    else:
        ws.append(["Message", "SQL result has no columns."])

    style_worksheet(ws)
    return ws


def generate_excel_report(
    agent_result,
    results,
    history,
    output_path,
    sql_result=None
):
    workbook = Workbook()

    # Executive Summary
    summary = workbook.active
    summary.title = "Executive Summary"

    summary.append(["AI DATABASE ANALYST REPORT", ""])
    summary.append([
        "Generated At",
        datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ])
    summary.append([
        "Analysis Mode",
        agent_result.get("mode", "Unknown")
    ])
    summary.append([
        "Overall Success",
        agent_result.get("success", False)
    ])
    summary.append([
        "Analytics Executed",
        agent_result.get("analytics_executed", False)
    ])
    summary.append([
        "Analytics Complete",
        agent_result.get("analytics_complete", False)
    ])
    summary.append([
        "SQL Executed",
        agent_result.get("sql_executed", False)
    ])
    summary.append([
        "SQL Complete",
        agent_result.get("sql_complete", False)
    ])
    summary.append([
        "Analytics Tools Successful",
        len(results)
    ])
    summary.append([
        "Analytics Tools Available",
        len(ANALYTICS_TOOLS)
    ])
    summary.append([
        "Selected Tables",
        json.dumps(
            agent_result.get("selected_tables", []),
            default=str
        )
    ])
    summary.append([
        "Analytics Error",
        agent_result.get("analytics_error", "") or ""
    ])
    summary.append([
        "SQL Error",
        agent_result.get("sql_error", "") or ""
    ])
    summary.append([
        "AI Answer",
        agent_result.get("answer", "")
    ])

    summary.column_dimensions["A"].width = 30
    summary.column_dimensions["B"].width = 100

    for row in summary.iter_rows():
        for cell in row:
            cell.alignment = Alignment(
                vertical="top",
                wrap_text=True
            )

    summary["A1"].font = Font(
        bold=True,
        size=16,
        color="FFFFFF"
    )
    summary["A1"].fill = PatternFill(
        "solid",
        fgColor="1F4E78"
    )

    # Analytics sheets
    for tool_name, data in results.items():
        title = SHEET_TITLES.get(
            tool_name,
            tool_name
        )

        write_key_value_sheet(
            workbook,
            title,
            data
        )

    # SQL query sheet
    sql_sheet = workbook.create_sheet("SQL Query")
    sql_sheet.append(["Generated SQL"])
    sql_sheet.append([
        agent_result.get("sql") or "No SQL query available."
    ])
    sql_sheet.column_dimensions["A"].width = 120

    for row in sql_sheet.iter_rows():
        for cell in row:
            cell.alignment = Alignment(
                vertical="top",
                wrap_text=True
            )

    sql_sheet["A1"].font = Font(
        bold=True,
        color="FFFFFF"
    )
    sql_sheet["A1"].fill = PatternFill(
        "solid",
        fgColor="1F4E78"
    )

    # SQL result sheet
    write_sql_result_sheet(
        workbook,
        sql_result
    )

    # Recommendations
    ws = workbook.create_sheet("Recommendations")
    ws.append(["No.", "Recommendation"])

    for index, recommendation in enumerate(
        recommendations_from_results(results),
        start=1
    ):
        ws.append([index, recommendation])

    style_worksheet(ws)

    # Tool execution history
    ws = workbook.create_sheet("Tool Execution")
    ws.append([
        "Tool",
        "Status",
        "Arguments",
        "Error"
    ])

    for entry in history:
        ws.append([
            get_tool_name(entry),
            get_tool_status(entry),
            json.dumps(
                entry.get("arguments", {}),
                default=str
            ),
            str(entry.get("error", "")),
        ])

    style_worksheet(ws)

    # Execution summary
    execution_summary = agent_result.get(
        "execution_summary",
        {}
    )

    if isinstance(execution_summary, dict):
        write_key_value_sheet(
            workbook,
            "Execution Summary",
            execution_summary
        )

    workbook.save(output_path)


# ============================================================
# PDF HELPERS
# ============================================================

def pdf_safe(value):
    value = str(value)
    value = value.replace("&", "&amp;")
    value = value.replace("<", "&lt;")
    value = value.replace(">", "&gt;")
    return value


def make_paragraph(value, style):
    return Paragraph(
        pdf_safe(value),
        style
    )


def make_pdf_rows(rows, styles):
    """
    Convert cell text to Paragraph objects and split long values
    into multiple physical rows. This prevents one oversized row
    from making the whole PDF table impossible to paginate.
    """

    output = []

    for row_index, row in enumerate(rows):
        prepared_cells = []

        for value in row:
            if isinstance(value, Paragraph):
                prepared_cells.append([value])
                continue

            chunks = split_long_text(value)

            prepared_cells.append([
                Paragraph(
                    pdf_safe(chunk),
                    styles["cell"]
                )
                for chunk in chunks
            ])

        max_chunks = max(
            len(cell_chunks)
            for cell_chunks in prepared_cells
        )

        for chunk_index in range(max_chunks):
            new_row = []

            for cell_chunks in prepared_cells:
                if chunk_index < len(cell_chunks):
                    new_row.append(
                        cell_chunks[chunk_index]
                    )
                else:
                    new_row.append(
                        Paragraph("", styles["cell"])
                    )

            output.append(new_row)

    return output


def build_pdf_table(
    rows,
    col_widths,
    styles,
    repeat_rows=1
):
    wrapped_rows = make_pdf_rows(
        rows,
        styles
    )

    table = LongTable(
        wrapped_rows,
        colWidths=col_widths,
        repeatRows=repeat_rows,
        splitByRow=1,
        hAlign="LEFT"
    )

    table.setStyle(TableStyle([
        (
            "BACKGROUND",
            (0, 0),
            (-1, 0),
            colors.HexColor("#1F4E78")
        ),
        (
            "TEXTCOLOR",
            (0, 0),
            (-1, 0),
            colors.white
        ),
        (
            "FONTNAME",
            (0, 0),
            (-1, 0),
            "Helvetica-Bold"
        ),
        (
            "FONTSIZE",
            (0, 0),
            (-1, -1),
            7
        ),
        (
            "GRID",
            (0, 0),
            (-1, -1),
            0.35,
            colors.grey
        ),
        (
            "VALIGN",
            (0, 0),
            (-1, -1),
            "TOP"
        ),
        (
            "ROWBACKGROUNDS",
            (0, 1),
            (-1, -1),
            [
                colors.white,
                colors.HexColor("#EAF0F6")
            ]
        ),
        (
            "LEFTPADDING",
            (0, 0),
            (-1, -1),
            4
        ),
        (
            "RIGHTPADDING",
            (0, 0),
            (-1, -1),
            4
        ),
        (
            "TOPPADDING",
            (0, 0),
            (-1, -1),
            4
        ),
        (
            "BOTTOMPADDING",
            (0, 0),
            (-1, -1),
            4
        ),
    ]))

    return table


def add_report_text(story, text_value, body_style):
    """
    Render a long Markdown-like answer as separate paragraphs
    instead of one enormous Paragraph flowable.
    """

    if not text_value:
        story.append(
            Paragraph("No report text available.", body_style)
        )
        return

    lines = str(text_value).splitlines()

    for line in lines:
        line = line.strip()

        if not line:
            story.append(Spacer(1, 4))
            continue

        # Remove basic Markdown markers for readable PDF output.
        line = re.sub(r"^#{1,6}\s*", "", line)
        line = line.replace("**", "")
        line = line.replace("__", "")
        line = line.replace("`", "")

        chunks = split_long_text(line, 1000)

        for chunk in chunks:
            story.append(
                Paragraph(
                    pdf_safe(chunk),
                    body_style
                )
            )
            story.append(Spacer(1, 3))


def make_pdf_styles():
    base = getSampleStyleSheet()

    return {
        "title": ParagraphStyle(
            "ReportTitle",
            parent=base["Title"],
            alignment=TA_CENTER,
            textColor=colors.HexColor("#1F4E78"),
            fontSize=19,
            leading=23,
            spaceAfter=14
        ),

        "section": ParagraphStyle(
            "SectionHeading",
            parent=base["Heading2"],
            textColor=colors.HexColor("#1F4E78"),
            fontSize=12,
            leading=15,
            spaceBefore=12,
            spaceAfter=7,
            keepWithNext=True
        ),

        "body": ParagraphStyle(
            "ReportBody",
            parent=base["BodyText"],
            fontSize=8,
            leading=11,
            splitLongWords=1,
            spaceAfter=3
        ),

        "cell": ParagraphStyle(
            "TableCell",
            parent=base["BodyText"],
            fontSize=7,
            leading=9,
            splitLongWords=1,
            spaceAfter=0
        ),

        "small": ParagraphStyle(
            "SmallText",
            parent=base["BodyText"],
            fontSize=7,
            leading=9
        )
    }


# ============================================================
# PDF REPORT
# ============================================================

def generate_pdf_report(
    agent_result,
    results,
    history,
    output_path,
    sql_result=None
):
    styles = make_pdf_styles()

    document = SimpleDocTemplate(
        str(output_path),
        pagesize=landscape(A4),
        rightMargin=30,
        leftMargin=30,
        topMargin=30,
        bottomMargin=30,
        title="AI Database Analyst Report",
        author="AI Database Analyst"
    )

    story = []

    # Title
    story.append(
        Paragraph(
            "AI DATABASE ANALYST REPORT",
            styles["title"]
        )
    )

    story.append(
        Paragraph(
            "Generated: "
            + datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            styles["body"]
        )
    )

    story.append(
        Paragraph(
            "Analysis Mode: "
            + pdf_safe(agent_result.get("mode", "Unknown")),
            styles["body"]
        )
    )

    story.append(
        Paragraph(
            "Overall Success: "
            + str(agent_result.get("success", False)),
            styles["body"]
        )
    )

    story.append(Spacer(1, 10))

    # Executive summary
    story.append(
        Paragraph(
            "Executive Summary",
            styles["section"]
        )
    )

    add_report_text(
        story,
        agent_result.get(
            "answer",
            "No AI summary available."
        ),
        styles["body"]
    )

    story.append(Spacer(1, 10))

    # Workflow status
    story.append(
        Paragraph(
            "Workflow Execution Summary",
            styles["section"]
        )
    )

    summary_rows = [
        ["Metric", "Value"],
        [
            "Analytics executed",
            str(agent_result.get("analytics_executed", False))
        ],
        [
            "Analytics complete",
            str(agent_result.get("analytics_complete", False))
        ],
        [
            "SQL executed",
            str(agent_result.get("sql_executed", False))
        ],
        [
            "SQL complete",
            str(agent_result.get("sql_complete", False))
        ],
        [
            "Analytics tools available",
            str(len(ANALYTICS_TOOLS))
        ],
        [
            "Successful Analytics tools",
            str(len(results))
        ],
        [
            "SQL explanation complete",
            str(
                agent_result.get(
                    "sql_explanation_complete",
                    False
                )
            )
        ],
    ]

    story.append(
        build_pdf_table(
            summary_rows,
            [300, 200],
            styles
        )
    )

    # Analytics sections
    for tool_name, data in results.items():
        story.append(
            Paragraph(
                tool_name.replace("_", " ").title(),
                styles["section"]
            )
        )

        rows = [["Field", "Value"]]

        for key, value in flatten_data(data):
            rows.append([key, value])

        if len(rows) == 1:
            rows.append(["No result fields", ""])

        story.append(
            build_pdf_table(
                rows,
                [220, 500],
                styles
            )
        )

        story.append(Spacer(1, 8))

    # SQL query
    story.append(
        Paragraph(
            "SQL Business Analysis",
            styles["section"]
        )
    )

    story.append(
        Paragraph(
            "Generated SQL",
            styles["body"]
        )
    )

    sql_text = agent_result.get("sql") or (
        "No SQL query was generated."
    )

    add_report_text(
        story,
        sql_text,
        styles["small"]
    )

    # SQL results
    story.append(
        Paragraph(
            "Actual SQL Server Results",
            styles["section"]
        )
    )

    if isinstance(sql_result, dict):
        columns = sql_result.get("columns", [])
        rows_data = sql_result.get("rows", [])

        if (
            isinstance(columns, list)
            and isinstance(rows_data, list)
            and columns
        ):
            sql_rows = [columns]

            for row in rows_data:
                if isinstance(row, dict):
                    sql_rows.append([
                        str(row.get(column, ""))
                        for column in columns
                    ])

                elif isinstance(row, (list, tuple)):
                    sql_rows.append([
                        str(value) for value in row
                    ])

                else:
                    sql_rows.append([str(row)])

            # Dynamically allocate the available page width.
            available_width = 720
            column_width = available_width / max(
                len(columns), 1
            )

            story.append(
                build_pdf_table(
                    sql_rows,
                    [column_width] * len(columns),
                    styles
                )
            )

            if not rows_data:
                story.append(
                    Paragraph(
                        "The SQL query returned zero rows.",
                        styles["body"]
                    )
                )

        else:
            add_report_text(
                story,
                json.dumps(
                    sql_result,
                    indent=2,
                    default=str
                ),
                styles["body"]
            )
    else:
        story.append(
            Paragraph(
                "SQL execution result is not available.",
                styles["body"]
            )
        )

    # Recommendations
    story.append(
        Paragraph(
            "Data Quality Recommendations",
            styles["section"]
        )
    )

    recommendations = recommendations_from_results(results)

    for index, recommendation in enumerate(
        recommendations,
        start=1
    ):
        story.append(
            Paragraph(
                f"{index}. {pdf_safe(recommendation)}",
                styles["body"]
            )
        )

    # Tool history
    story.append(PageBreak())

    story.append(
        Paragraph(
            "MCP Tool Execution History",
            styles["section"]
        )
    )

    history_rows = [[
        "Tool",
        "Status",
        "Arguments",
        "Error"
    ]]

    for entry in history:
        history_rows.append([
            get_tool_name(entry),
            get_tool_status(entry),
            json.dumps(
                entry.get("arguments", {}),
                default=str
            ),
            str(entry.get("error", "")),
        ])

    if len(history_rows) == 1:
        history_rows.append([
            "No tool history",
            "",
            "",
            ""
        ])

    story.append(
        build_pdf_table(
            history_rows,
            [130, 70, 350, 170],
            styles
        )
    )

    # Execution summary details
    execution_summary = agent_result.get(
        "execution_summary",
        {}
    )

    if isinstance(execution_summary, dict):
        story.append(
            Paragraph(
                "Execution Counters",
                styles["section"]
            )
        )

        summary_rows = [["Metric", "Value"]]

        for key, value in execution_summary.items():
            summary_rows.append([
                key.replace("_", " ").title(),
                str(value)
            ])

        story.append(
            build_pdf_table(
                summary_rows,
                [300, 200],
                styles
            )
        )

    document.build(story)


# ============================================================
# MAIN REPORT GENERATOR
# ============================================================

def generate_reports(agent_result, output_dir=OUTPUT_DIR):
    """
    Generate Excel and PDF reports from DatabaseAnalystAgent.ask().

    Includes:
    - Analytics MCP results
    - SQL query
    - SQL Server result rows
    - Tool execution history
    - Workflow status and errors
    """

    if not isinstance(agent_result, dict):
        raise TypeError(
            "agent_result must be a dictionary returned by agent.ask()."
        )

    output_dir = Path(output_dir)
    output_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    history = get_history(agent_result)
    results = get_analytics_results(history)

    sql_result = get_sql_result(
        agent_result,
        history
    )

    excel_path, pdf_path = create_timestamped_paths(
        output_dir
    )

    excel_created = False
    pdf_created = False
    errors = []

    try:
        generate_excel_report(
            agent_result,
            results,
            history,
            excel_path,
            sql_result
        )

        excel_created = True

    except Exception as exc:
        errors.append(
            f"Excel report failed: {type(exc).__name__}: {exc}"
        )

    try:
        generate_pdf_report(
            agent_result,
            results,
            history,
            pdf_path,
            sql_result
        )

        pdf_created = True

    except Exception as exc:
        errors.append(
            f"PDF report failed: {type(exc).__name__}: {exc}"
        )

    return {
        "success": excel_created and pdf_created,
        "excel_created": excel_created,
        "pdf_created": pdf_created,
        "excel_path": (
            str(excel_path.resolve())
            if excel_created
            else None
        ),
        "pdf_path": (
            str(pdf_path.resolve())
            if pdf_created
            else None
        ),
        "analytics_tools_included": len(results),
        "analytics_tools_available": len(ANALYTICS_TOOLS),
        "sql_result_included": isinstance(sql_result, dict),
        "errors": errors
    }
