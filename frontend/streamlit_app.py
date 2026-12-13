
import json
import time
from pathlib import Path
from datetime import datetime

import pandas as pd
import plotly.express as px
import requests
import streamlit as st

try:
    from streamlit_autorefresh import st_autorefresh
    AUTO_REFRESH_AVAILABLE = True
except ImportError:
    AUTO_REFRESH_AVAILABLE = False


# ============================================================
# CONFIGURATION
# ============================================================

API_URL = "http://127.0.0.1:8000"

HEALTH_ENDPOINT = f"{API_URL}/health"
ANALYST_ENDPOINT = f"{API_URL}/api/analyst/ask"
DASHBOARD_ENDPOINT = f"{API_URL}/api/dashboard/overview"

PROJECT_ROOT = Path(__file__).resolve().parents[1]
REPORT_FOLDER = PROJECT_ROOT / "generated_reports"

REFRESH_INTERVAL = 30


# ============================================================
# PAGE CONFIGURATION
# ============================================================

st.set_page_config(
    page_title="Nexus AI | Database Intelligence",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)


# ============================================================
# CSS
# ============================================================

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

html, body, [class*="css"] {
    font-family: 'Inter', sans-serif;
}

.stApp {
    background: #0b1120;
    color: #e8edf7;
}

[data-testid="stSidebar"] {
    background: #101a2c;
    border-right: 1px solid #263750;
}

[data-testid="stSidebar"] * {
    color: #dce5f5;
}

/* Main heading */
.main-title {
    font-size: 30px;
    font-weight: 800;
    color: #ffffff;
    margin-bottom: 5px;
}

.sub-title {
    color: #91a3bf;
    font-size: 13px;
    margin-bottom: 22px;
}

/* Center all dashboard section headings */
.section-heading {
    color: #f1f5fc;
    font-size: 21px;
    font-weight: 750;
    text-align: center !important;
    width: 100%;
    display: block;
    margin-top: 25px;
    margin-bottom: 20px;
}

/* Center individual chart headings */
.chart-heading {
    color: #e8edf7;
    font-size: 16px;
    font-weight: 700;
    text-align: center !important;
    width: 100%;
    display: block;
    margin-top: 12px;
    margin-bottom: 12px;
}

/* KPI cards */
.kpi-card {
    background: linear-gradient(135deg, #17243a, #202e48);
    border: 1px solid #30415e;
    border-radius: 15px;
    padding: 19px;
    min-height: 145px;
    box-shadow: 0 6px 22px rgba(0,0,0,0.2);
    transition: 0.2s ease;
}

.kpi-card:hover {
    border-color: #6585b8;
    transform: translateY(-2px);
}

.kpi-top {
    display: flex;
    justify-content: space-between;
    align-items: center;
}

.kpi-label {
    color: #a8b7ce;
    font-size: 13px;
    font-weight: 600;
}

.kpi-icon {
    font-size: 24px;
}

.kpi-value {
    color: #ffffff;
    font-size: 29px;
    font-weight: 800;
    margin-top: 15px;
}

.kpi-subtitle {
    color: #91a2bb;
    font-size: 11px;
    margin-top: 7px;
}

.accent-blue { border-left: 4px solid #60a5fa; }
.accent-green { border-left: 4px solid #34d399; }
.accent-purple { border-left: 4px solid #a78bfa; }
.accent-orange { border-left: 4px solid #fbbf24; }
.accent-pink { border-left: 4px solid #fb7185; }
.accent-cyan { border-left: 4px solid #22d3ee; }

.stButton > button {
    border-radius: 9px;
    border: 1px solid #385579;
    background: #1b3150;
    color: white;
    font-weight: 600;
}

.stButton > button:hover {
    background: #29476f;
    border-color: #5b8bc4;
    color: white;
}

.stTextInput input, .stTextArea textarea {
    background: #152238;
    color: white;
    border: 1px solid #344965;
    border-radius: 9px;
}

div[data-testid="stDataFrame"] {
    border: 1px solid #30415e;
    border-radius: 10px;
}

div[data-testid="stMetric"] {
    background: #17243a;
    border: 1px solid #30415e;
    padding: 15px;
    border-radius: 12px;
}

hr {
    border-color: #283851;
}
</style>
""", unsafe_allow_html=True)


# ============================================================
# SESSION STATE
# ============================================================

DEFAULT_STATE = {
    "messages": [],
    "last_result": None,
    "dashboard_data": None,
    "backend_status": False,
    "execution_history": [],
    "dashboard_error": None,
    "last_dashboard_fetch": None,
    "current_page": "Dashboard"
}

for key, value in DEFAULT_STATE.items():
    if key not in st.session_state:
        st.session_state[key] = value


# ============================================================
# DATA HELPERS
# ============================================================

def safe_float(value):
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


def format_number(value):
    number = safe_float(value)

    if abs(number) >= 1_000_000:
        return f"{number / 1_000_000:.2f}M"

    if abs(number) >= 1_000:
        return f"{number / 1_000:.2f}K"

    return f"{number:,.0f}"


def format_revenue(value):
    return format_number(value)


def make_dataframe(data):
    if isinstance(data, pd.DataFrame):
        return data.copy()

    if isinstance(data, list):
        return pd.DataFrame(data)

    if isinstance(data, dict):
        if "rows" in data:
            rows = data.get("rows", [])
            columns = data.get("columns", [])

            if rows and isinstance(rows[0], dict):
                return pd.DataFrame(rows)

            return pd.DataFrame(rows, columns=columns or None)

        return pd.DataFrame(data)

    return pd.DataFrame()


def normalize_column(value):
    return str(value).lower().replace("_", "").replace(" ", "")


def find_column(df, candidates):
    if df is None or df.empty:
        return None

    columns = {
        normalize_column(column): column
        for column in df.columns
    }

    for candidate in candidates:
        key = normalize_column(candidate)

        if key in columns:
            return columns[key]

    return None


def get_kpi(kpis, *names):
    if not isinstance(kpis, dict):
        return 0

    normalized = {
        normalize_column(key): value
        for key, value in kpis.items()
    }

    for name in names:
        key = normalize_column(name)

        if key in normalized:
            return normalized[key]

    return 0


# ============================================================
# BACKEND HEALTH
# ============================================================

def check_backend():
    try:
        response = requests.get(
            HEALTH_ENDPOINT,
            timeout=5
        )
        response.raise_for_status()

        st.session_state.backend_status = True
        return True

    except requests.RequestException:
        st.session_state.backend_status = False
        return False


# ============================================================
# DASHBOARD API
# ============================================================

def fetch_dashboard(force=False):

    if (
        not force
        and st.session_state.dashboard_data is not None
        and st.session_state.last_dashboard_fetch is not None
    ):
        elapsed = time.time() - st.session_state.last_dashboard_fetch

        if elapsed < REFRESH_INTERVAL:
            return st.session_state.dashboard_data

    try:
        response = requests.get(
            DASHBOARD_ENDPOINT,
            timeout=120
        )

        response.raise_for_status()

        data = response.json()

        if not data.get("success", False):
            raise ValueError(
                data.get("error", "Dashboard API returned unsuccessful response.")
            )

        st.session_state.dashboard_data = data
        st.session_state.dashboard_error = None
        st.session_state.last_dashboard_fetch = time.time()

        return data

    except Exception as exc:
        st.session_state.dashboard_error = str(exc)
        return st.session_state.dashboard_data


# ============================================================
# ANALYST API
# ============================================================

def ask_analyst(question):
    started = time.time()

    response = requests.post(
        ANALYST_ENDPOINT,
        json={"question": question},
        timeout=(5, 600)
    )

    response.raise_for_status()

    result = response.json()

    elapsed = round(time.time() - started, 2)

    st.session_state.last_result = result

    st.session_state.execution_history.append({
        "question": question,
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "duration_seconds": elapsed,
        "status": "Success"
    })

    return result


def extract_result_text(result):
    if isinstance(result, dict):
        for key in [
            "answer", "response", "message",
            "result", "summary", "error"
        ]:
            if key in result:
                value = result[key]

                if isinstance(value, (dict, list)):
                    return json.dumps(value, indent=2, default=str)

                return str(value)

        return json.dumps(result, indent=2, default=str)

    if isinstance(result, list):
        return json.dumps(result, indent=2, default=str)

    return str(result)


# ============================================================
# CENTERED HEADINGS
# ============================================================

def section_heading(title):
    st.markdown(
        f'<div class="section-heading">{title}</div>',
        unsafe_allow_html=True
    )


def chart_heading(title):
    st.markdown(
        f'<div class="chart-heading">{title}</div>',
        unsafe_allow_html=True
    )


# ============================================================
# KPI CARD
# ============================================================

def metric_card(title, value, subtitle, icon, accent):
    st.markdown(
        f"""
        <div class="kpi-card {accent}">
            <div class="kpi-top">
                <span class="kpi-label">{title}</span>
                <span class="kpi-icon">{icon}</span>
            </div>
            <div class="kpi-value">{value}</div>
            <div class="kpi-subtitle">{subtitle}</div>
        </div>
        """,
        unsafe_allow_html=True
    )


# ============================================================
# CHART STYLING
# ============================================================

def style_chart(fig, height=360):
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        height=height,
        margin=dict(l=15, r=20, t=25, b=15),
        font=dict(
            family="Inter",
            color="#dce5f5",
            size=11
        ),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="center",
            x=0.5
        )
    )

    fig.update_xaxes(
        showgrid=True,
        gridcolor="rgba(130,150,180,0.12)"
    )

    fig.update_yaxes(
        showgrid=True,
        gridcolor="rgba(130,150,180,0.12)"
    )

    return fig


# ============================================================
# MONTHLY DATA PREPARATION
# ============================================================

def prepare_monthly_data(df):
    if df.empty:
        return df

    df = df.copy()

    date_col = find_column(
        df,
        [
            "RevenueMonth",
            "OrderMonth",
            "Period",
            "Month",
            "OrderDate"
        ]
    )

    if date_col:
        df["_ChartMonth"] = pd.to_datetime(
            df[date_col],
            errors="coerce"
        )

        if df["_ChartMonth"].isna().all():
            df["_ChartMonth"] = pd.to_datetime(
                df[date_col].astype(str) + "-01",
                errors="coerce"
            )

        df = df.dropna(subset=["_ChartMonth"])
        df = df.sort_values("_ChartMonth")

    return df


# ============================================================
# LINE CHART
# ============================================================

def render_line_chart(
    df,
    title,
    x_candidates,
    y_candidates,
    y_label
):
    chart_heading(title)

    if df.empty:
        st.info(f"No data available for {title}.")
        return

    chart_df = prepare_monthly_data(df)

    x_col = (
        "_ChartMonth"
        if "_ChartMonth" in chart_df.columns
        else find_column(chart_df, x_candidates)
    )

    y_col = find_column(chart_df, y_candidates)

    if not x_col or not y_col:
        st.warning(
            f"Cannot create {title}. Available columns: {list(df.columns)}"
        )
        return

    chart_df[y_col] = pd.to_numeric(
        chart_df[y_col],
        errors="coerce"
    )

    chart_df = chart_df.dropna(subset=[y_col])

    if chart_df.empty:
        st.info(f"No numeric data available for {title}.")
        return

    fig = px.line(
        chart_df,
        x=x_col,
        y=y_col,
        markers=True
    )

    fig.update_traces(
        line=dict(width=3),
        marker=dict(size=8),
        hovertemplate="%{x}<br>%{y:,.2f}<extra></extra>"
    )

    fig.update_layout(
        xaxis_title="Month",
        yaxis_title=y_label,
        title=dict(
            text="",
            x=0.5,
            xanchor="center"
        )
    )

    st.plotly_chart(
        style_chart(fig, 360),
        use_container_width=True
    )


# ============================================================
# MONTHLY ORDERS FALLBACK
# ============================================================

def derive_monthly_orders(recent_orders):

    df = make_dataframe(recent_orders)

    if df.empty:
        return pd.DataFrame()

    date_col = find_column(
        df,
        ["OrderDate", "Date", "OrderMonth"]
    )

    order_id_col = find_column(
        df,
        ["OrderID", "OrderId"]
    )

    if not date_col or not order_id_col:
        return pd.DataFrame()

    df["_OrderDate"] = pd.to_datetime(
        df[date_col],
        errors="coerce"
    )

    df = df.dropna(subset=["_OrderDate"])

    if df.empty:
        return pd.DataFrame()

    monthly = (
        df.drop_duplicates(subset=[order_id_col])
        .set_index("_OrderDate")
        .resample("MS")[order_id_col]
        .count()
        .reset_index(name="TotalOrders")
    )

    monthly.rename(
        columns={"_OrderDate": "OrderMonth"},
        inplace=True
    )

    return monthly


# ============================================================
# DONUT / PIE CHART
# ============================================================

def render_donut_chart(
    df,
    title,
    name_candidates,
    value_candidates
):
    chart_heading(title)

    if df.empty:
        st.info(f"No data available for {title}.")
        return

    name_col = find_column(df, name_candidates)
    value_col = find_column(df, value_candidates)

    if not name_col or not value_col:
        st.warning(
            f"Cannot create {title}. Available columns: {list(df.columns)}"
        )
        return

    chart_df = df.copy()

    chart_df[value_col] = pd.to_numeric(
        chart_df[value_col],
        errors="coerce"
    )

    chart_df = chart_df.dropna(subset=[value_col])

    if chart_df.empty:
        st.info(f"No valid values available for {title}.")
        return

    fig = px.pie(
        chart_df,
        names=name_col,
        values=value_col,
        hole=0.58
    )

    fig.update_traces(
        textposition="inside",
        textinfo="percent+label"
    )

    fig.update_layout(
        showlegend=True,
        legend_title_text="",
        title=dict(
            text="",
            x=0.5,
            xanchor="center"
        )
    )

    st.plotly_chart(
        style_chart(fig, 380),
        use_container_width=True
    )


# ============================================================
# BAR CHART
# ============================================================

def render_bar_chart(
    df,
    title,
    category_candidates,
    value_candidates,
    height=350
):
    chart_heading(title)

    if df.empty:
        st.info(f"No data available for {title}.")
        return

    category_col = find_column(df, category_candidates)
    value_col = find_column(df, value_candidates)

    if not category_col or not value_col:
        st.warning(
            f"Cannot create {title}. Available columns: {list(df.columns)}"
        )
        return

    chart_df = df.copy()

    chart_df[value_col] = pd.to_numeric(
        chart_df[value_col],
        errors="coerce"
    )

    chart_df = (
        chart_df.dropna(subset=[value_col])
        .sort_values(value_col, ascending=True)
        .tail(5)
    )

    if chart_df.empty:
        st.info(f"No values available for {title}.")
        return

    fig = px.bar(
        chart_df,
        x=value_col,
        y=category_col,
        orientation="h",
        text=value_col
    )

    fig.update_traces(
        texttemplate="%{text:,.2s}",
        textposition="outside"
    )

    fig.update_layout(
        xaxis_title="Sales / Revenue",
        yaxis_title="",
        showlegend=False,
        title=dict(
            text="",
            x=0.5,
            xanchor="center"
        )
    )

    st.plotly_chart(
        style_chart(fig, height),
        use_container_width=True
    )


# ============================================================
# DATA TABLE
# ============================================================

def render_table(data, title):

    section_heading(title)

    df = make_dataframe(data)

    if df.empty:
        st.info("No records available.")
        return

    st.dataframe(
        df,
        use_container_width=True,
        hide_index=True
    )


# ============================================================
# DASHBOARD
# ============================================================

def render_dashboard():

    if AUTO_REFRESH_AVAILABLE:
        st_autorefresh(
            interval=REFRESH_INTERVAL * 1000,
            key="nexus_dashboard_refresh"
        )

    st.markdown(
        """
        <div class="main-title">
            📊 Overall Business Dashboard
        </div>
        <div class="sub-title">
            Business performance, customer insights,
            product analytics and revenue intelligence.
        </div>
        """,
        unsafe_allow_html=True
    )

    button_col, _ = st.columns([1, 5])

    with button_col:
        if st.button("↻ Refresh Dashboard"):
            fetch_dashboard(force=True)
            st.rerun()

    dashboard_data = fetch_dashboard()

    if not dashboard_data:
        st.error("Unable to load dashboard data.")

        if st.session_state.dashboard_error:
            st.code(st.session_state.dashboard_error)

        return

    kpis = dashboard_data.get("kpis", {})
    charts = dashboard_data.get("charts", {})

    # --------------------------------------------------------
    # KPI SECTION
    # --------------------------------------------------------

    section_heading("Business Performance KPIs")

    total_revenue = get_kpi(
        kpis, "total_revenue", "revenue", "TotalRevenue"
    )

    total_orders = get_kpi(
        kpis, "total_orders", "orders", "TotalOrders"
    )

    total_customers = get_kpi(
        kpis, "total_customers", "customers", "TotalCustomers"
    )

    total_products = get_kpi(
        kpis, "total_products", "products", "TotalProducts"
    )

    total_units = get_kpi(
        kpis,
        "total_units_sold",
        "total_units",
        "units_sold",
        "TotalUnitsSold"
    )

    average_order_value = get_kpi(
        kpis,
        "average_order_value",
        "avg_order_value",
        "AverageOrderValue"
    )

    first_row = st.columns(3)

    with first_row[0]:
        metric_card(
            "Total Revenue",
            format_revenue(total_revenue),
            "Total revenue generated",
            "💰",
            "accent-green"
        )

    with first_row[1]:
        metric_card(
            "Total Orders",
            format_number(total_orders),
            "Total recorded orders",
            "🛒",
            "accent-blue"
        )

    with first_row[2]:
        metric_card(
            "Total Customers",
            format_number(total_customers),
            "Customers in database",
            "👥",
            "accent-purple"
        )

    second_row = st.columns(3)

    with second_row[0]:
        metric_card(
            "Total Products",
            format_number(total_products),
            "Products in catalog",
            "📦",
            "accent-orange"
        )

    with second_row[1]:
        metric_card(
            "Units Sold",
            format_number(total_units),
            "Total quantity purchased",
            "📈",
            "accent-cyan"
        )

    with second_row[2]:
        metric_card(
            "Average Order Value",
            format_revenue(average_order_value),
            "Revenue per order with items",
            "💳",
            "accent-pink"
        )

    # --------------------------------------------------------
    # CHART DATASETS
    # --------------------------------------------------------

    monthly_revenue = make_dataframe(
        charts.get("monthly_revenue", [])
    )

    monthly_orders = make_dataframe(
        charts.get("monthly_orders", [])
    )

    country_revenue = make_dataframe(
        charts.get("country_revenue", [])
    )

    category_revenue = make_dataframe(
        charts.get("category_revenue", [])
    )

    top_customers = make_dataframe(
        charts.get("top_customers", [])
    )

    top_cities = make_dataframe(
        charts.get("top_cities", [])
    )

    top_products = make_dataframe(
        charts.get("top_products", [])
    )

    product_regions = make_dataframe(
        charts.get("product_regions", [])
    )

    recent_orders = make_dataframe(
        charts.get("recent_orders", [])
    )

    # --------------------------------------------------------
    # REVENUE AND ORDER TRENDS
    # --------------------------------------------------------

    st.markdown("---")
    section_heading("Revenue & Order Trends")

    left, right = st.columns(2)

    with left:
        render_line_chart(
            monthly_revenue,
            "Monthly Revenue Trend",
            [
                "RevenueMonth",
                "Month",
                "Period",
                "OrderDate"
            ],
            [
                "TotalRevenue",
                "Total_Revenue",
                "Revenue",
                "TotalSales"
            ],
            "Revenue"
        )

    with right:
        if monthly_orders.empty:
            monthly_orders = derive_monthly_orders(recent_orders)

        if not monthly_orders.empty:
            render_line_chart(
                monthly_orders,
                "Monthly Orders Trend",
                [
                    "OrderMonth",
                    "Month",
                    "Period",
                    "OrderDate"
                ],
                [
                    "TotalOrders",
                    "Total_Orders",
                    "OrderCount",
                    "Orders"
                ],
                "Orders"
            )
        else:
            chart_heading("Monthly Orders Trend")
            st.warning(
                "Monthly order data is not available. "
                "Add monthly_orders to the backend response "
                "for the complete historical trend."
            )

    # --------------------------------------------------------
    # REVENUE DISTRIBUTION
    # --------------------------------------------------------

    st.markdown("---")
    section_heading("Revenue Distribution")

    left, right = st.columns(2)

    with left:
        render_donut_chart(
            country_revenue,
            "Revenue by Country",
            ["Country"],
            [
                "TotalRevenue",
                "Total_Revenue",
                "Revenue",
                "TotalSales"
            ]
        )

    with right:
        render_donut_chart(
            category_revenue,
            "Revenue by Product Category",
            ["Category", "ProductCategory"],
            [
                "TotalRevenue",
                "Total_Revenue",
                "Revenue",
                "TotalSales"
            ]
        )

    # --------------------------------------------------------
    # TOP BUSINESS PERFORMERS
    # --------------------------------------------------------

    st.markdown("---")
    section_heading("Top Business Performers")

    columns = st.columns(3)

    with columns[0]:
        render_bar_chart(
            top_customers,
            "Top 5 Customers by Revenue",
            ["CustomerName", "Customer"],
            [
                "TotalRevenue",
                "Total_Revenue",
                "Revenue",
                "TotalSales"
            ]
        )

    with columns[1]:
        render_bar_chart(
            top_cities,
            "Top 5 Cities by Sales",
            ["City"],
            [
                "TotalSales",
                "TotalRevenue",
                "Total_Sales",
                "Revenue"
            ]
        )

    with columns[2]:
        render_bar_chart(
            top_products,
            "Top 5 Products by Revenue",
            ["ProductName", "Product"],
            [
                "TotalRevenue",
                "Total_Revenue",
                "Revenue",
                "TotalSales"
            ]
        )

    # --------------------------------------------------------
    # CUSTOMER ORDER PERFORMANCE
    # --------------------------------------------------------

    st.markdown("---")
    section_heading("Customer Order Performance")

    left, right = st.columns(2)

    with left:
        render_bar_chart(
            top_customers,
            "Top 5 Customers by Orders",
            ["CustomerName", "Customer"],
            [
                "TotalOrders",
                "Total_Orders",
                "OrderCount",
                "Orders"
            ]
        )

    with right:
        render_bar_chart(
            top_cities,
            "Top 5 Cities by Orders",
            ["City"],
            [
                "TotalOrders",
                "Total_Orders",
                "OrderCount",
                "Orders"
            ]
        )

    # --------------------------------------------------------
    # TABLES
    # --------------------------------------------------------

    st.markdown("---")

    render_table(
        product_regions,
        "Product and Country Performance"
    )

    render_table(
        country_revenue,
        "Country Revenue Details"
    )

    render_table(
        recent_orders,
        "Recent Orders"
    )

    # --------------------------------------------------------
    # DIAGNOSTICS
    # --------------------------------------------------------

    st.markdown("---")
    section_heading("Dashboard Information")

    generated_at = dashboard_data.get(
        "generated_at",
        "Not available"
    )

    st.caption(
        f"Last generated: {generated_at} | "
        f"Refresh interval: {REFRESH_INTERVAL} seconds"
    )

    with st.expander("Dashboard data diagnostics"):
        st.write("KPI fields:", list(kpis.keys()))
        st.write("Monthly revenue fields:", list(monthly_revenue.columns))
        st.write("Monthly order fields:", list(monthly_orders.columns))
        st.write("Country revenue fields:", list(country_revenue.columns))
        st.write("Category revenue fields:", list(category_revenue.columns))
        st.write("Top customer fields:", list(top_customers.columns))
        st.write("Top city fields:", list(top_cities.columns))
        st.write("Top product fields:", list(top_products.columns))


# ============================================================
# AI ANALYST
# ============================================================

def render_ai_analyst():

    st.markdown(
        """
        <div class="main-title">🤖 AI Database Analyst</div>
        <div class="sub-title">
            Ask questions about your SQL Server database
            using Ollama and MCP tools.
        </div>
        """,
        unsafe_allow_html=True
    )

    suggestions = [
        "Show me the top 5 customers by total revenue.",
        "Which cities generate the highest sales?",
        "Show total revenue by country.",
        "Analyze missing values in all tables.",
        "Find duplicate records in my database.",
        "Give me a complete database quality report."
    ]

    st.markdown("### Suggested Questions")

    suggestion_columns = st.columns(2)

    for index, question in enumerate(suggestions):
        with suggestion_columns[index % 2]:
            if st.button(
                question,
                key=f"suggestion_{index}",
                use_container_width=True
            ):
                st.session_state.pending_question = question

    st.markdown("---")

    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    question = st.chat_input(
        "Ask your database anything..."
    )

    pending = st.session_state.pop(
        "pending_question",
        None
    )

    if pending:
        question = pending

    if question:

        st.session_state.messages.append({
            "role": "user",
            "content": question
        })

        with st.chat_message("user"):
            st.markdown(question)

        with st.chat_message("assistant"):

            with st.spinner("Nexus AI is analyzing your database..."):

                try:
                    result = ask_analyst(question)

                    answer = extract_result_text(result)

                    st.markdown(answer)

                    st.session_state.messages.append({
                        "role": "assistant",
                        "content": answer
                    })

                    with st.expander("Complete API response"):
                        st.json(result)

                except Exception as exc:

                    st.error(str(exc))

                    st.session_state.messages.append({
                        "role": "assistant",
                        "content": str(exc)
                    })

    if st.session_state.messages:
        if st.button("Clear Conversation"):
            st.session_state.messages = []
            st.session_state.last_result = None
            st.rerun()


# ============================================================
# ANALYTICS RESULTS
# ============================================================

def render_analytics_results():

    st.markdown(
        '<div class="main-title">📈 Analytics Results</div>',
        unsafe_allow_html=True
    )

    result = st.session_state.last_result

    if not result:
        st.info("Ask a question in AI Analyst first.")
        return

    if isinstance(result, dict):

        analytics = result.get(
            "analytics_results",
            result.get("analytics", [])
        )

        if analytics:
            st.markdown("### Analytics Tool Results")

            if isinstance(analytics, list):
                for index, item in enumerate(analytics):
                    with st.expander(f"Result {index + 1}"):
                        st.json(item)
            else:
                st.json(analytics)

        st.markdown("### Complete Response")
        st.json(result)

    else:
        st.write(result)


# ============================================================
# SQL INSIGHTS
# ============================================================

def render_sql_insights():

    st.markdown(
        '<div class="main-title">🗄️ SQL Insights</div>',
        unsafe_allow_html=True
    )

    result = st.session_state.last_result

    if not result:
        st.info("Ask a SQL question in AI Analyst first.")
        return

    if not isinstance(result, dict):
        st.write(result)
        return

    sql = (
        result.get("sql")
        or result.get("generated_sql")
        or result.get("query")
    )

    if sql:
        section_heading("Generated SQL")
        st.code(sql, language="sql")

    sql_results = (
        result.get("sql_result")
        or result.get("query_result")
        or result.get("data")
    )

    if sql_results:
        section_heading("SQL Results")

        df = make_dataframe(sql_results)

        if not df.empty:
            st.dataframe(
                df,
                use_container_width=True,
                hide_index=True
            )
        else:
            st.json(sql_results)

    tool_calls = result.get(
        "tool_calls",
        result.get("execution_steps", [])
    )

    if tool_calls:
        section_heading("SQL Execution Steps")
        st.json(tool_calls)


# ============================================================
# EXECUTION MONITOR
# ============================================================

def render_execution_monitor():

    st.markdown(
        '<div class="main-title">⚙️ Execution Monitor</div>',
        unsafe_allow_html=True
    )

    history = st.session_state.execution_history

    total = len(history)

    successful = sum(
        1 for item in history
        if item["status"] == "Success"
    )

    col1, col2, col3 = st.columns(3)

    col1.metric("Total Requests", total)
    col2.metric("Successful", successful)
    col3.metric("Failed", total - successful)

    st.markdown("---")

    if history:
        st.dataframe(
            pd.DataFrame(history),
            use_container_width=True,
            hide_index=True
        )
    else:
        st.info("No execution history available.")

    if st.session_state.last_result:
        with st.expander("Latest Agent Response"):
            st.json(st.session_state.last_result)


# ============================================================
# REPORTS
# ============================================================

def render_reports():

    st.markdown(
        '<div class="main-title">📄 Reports Center</div>',
        unsafe_allow_html=True
    )

    if not REPORT_FOLDER.exists():
        st.info("generated_reports folder does not exist.")
        return

    files = [
        file for file in REPORT_FOLDER.iterdir()
        if file.is_file()
        and file.suffix.lower() in [
            ".xlsx", ".xls", ".csv", ".pdf"
        ]
    ]

    if not files:
        st.info("No reports available.")
        return

    mime_types = {
        ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        ".xls": "application/vnd.ms-excel",
        ".csv": "text/csv",
        ".pdf": "application/pdf"
    }

    for file in sorted(
        files,
        key=lambda item: item.stat().st_mtime,
        reverse=True
    ):

        col1, col2, col3 = st.columns([4, 2, 2])

        with col1:
            st.write(f"📄 **{file.name}**")

        with col2:
            st.caption(
                f"{file.stat().st_size / 1024:.1f} KB"
            )

        with col3:
            with open(file, "rb") as report:
                st.download_button(
                    "Download",
                    report.read(),
                    file_name=file.name,
                    mime=mime_types.get(
                        file.suffix.lower(),
                        "application/octet-stream"
                    ),
                    key=f"download_{file.name}"
                )


# ============================================================
# SIDEBAR
# ============================================================

def render_sidebar():

    with st.sidebar:

        st.markdown("""
        <div style="padding:12px 5px 20px 5px;">
            <div style="
                font-size:26px;
                font-weight:800;
                color:#ffffff;
            ">
                ⚡ NEXUS AI
            </div>
            <div style="color:#91a4c0;font-size:11px;">
                DATABASE INTELLIGENCE PLATFORM
            </div>
        </div>
        """, unsafe_allow_html=True)

        st.markdown("---")

        if check_backend():
            st.success("Backend Connected")
        else:
            st.error("Backend Offline")

        st.markdown("---")
        st.markdown("### NAVIGATION")

        pages = [
            "Dashboard",
            "AI Analyst",
            "Analytics Results",
            "SQL Insights",
            "Execution Monitor",
            "Reports"
        ]

        selected = st.radio(
            "Select Module",
            pages,
            index=pages.index(st.session_state.current_page),
            label_visibility="collapsed"
        )

        st.session_state.current_page = selected

        st.markdown("---")
        st.markdown("### SYSTEM INFORMATION")

        st.caption("Database: AIAnalystDB")
        st.caption("Engine: Microsoft SQL Server")
        st.caption("AI Model: Ollama Qwen2.5:7B")
        st.caption("Backend: FastAPI")
        st.caption("Frontend: Streamlit")
        st.caption("Communication: MCP")

        st.markdown("---")

        if st.button("Clear Session Data", use_container_width=True):

            st.session_state.messages = []
            st.session_state.last_result = None
            st.session_state.execution_history = []
            st.session_state.dashboard_data = None
            st.session_state.last_dashboard_fetch = None

            st.rerun()

    return st.session_state.current_page


# ============================================================
# MAIN
# ============================================================

def main():

    selected_page = render_sidebar()

    if selected_page == "Dashboard":
        render_dashboard()

    elif selected_page == "AI Analyst":
        render_ai_analyst()

    elif selected_page == "Analytics Results":
        render_analytics_results()

    elif selected_page == "SQL Insights":
        render_sql_insights()

    elif selected_page == "Execution Monitor":
        render_execution_monitor()

    elif selected_page == "Reports":
        render_reports()


if __name__ == "__main__":
    main()
