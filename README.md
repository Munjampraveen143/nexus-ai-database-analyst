# 🚀 NEXUS AI – AI-Powered Database Analyst

**An AI-powered database analysis platform that transforms natural-language questions into actionable business insights.**

NEXUS AI is an intelligent database analyst built using **Python, Ollama (Qwen2.5:7B), Model Context Protocol (MCP), Microsoft SQL Server, FastAPI, and Streamlit**.

It enables users to interact with SQL Server databases using natural language, perform data analysis, discover business insights, and explore interactive dashboards without manually writing every SQL query.

---

## 📌 Project Overview

NEXUS AI simplifies database analysis by combining Large Language Models (LLMs), MCP tools, SQL Server, and business intelligence capabilities.

Users can ask questions such as:

- What is the total revenue?
- Show the top 5 customers by revenue.
- Which products generate the highest sales?
- Show monthly revenue trends.
- Which country generates the most revenue?
- Identify missing values and duplicate records.
- Analyze customer and product performance.

The AI agent interprets the question, identifies relevant database tables, selects the appropriate tools, executes validated analytical queries, and presents meaningful results.

---

## ✨ Key Features

### 🤖 1. AI-Powered Database Analyst

- Natural-language database interaction.
- AI-powered SQL query generation.
- Automatic database schema understanding.
- Context-aware analytical responses.
- Business insights from database records.
- Metric-focused query interpretation.

### 🗄️ 2. SQL Server Integration

- Microsoft SQL Server connectivity.
- Automatic schema discovery.
- Table and column identification.
- Database relationship understanding.
- SQL query execution.
- Read-only analytical query validation.

### 📊 3. Interactive Business Intelligence Dashboard

- Overall business performance metrics.
- Revenue and order KPIs.
- Customer performance analysis.
- Product performance analysis.
- Country-wise sales analysis.
- Revenue trends and distributions.
- Top 5 customer and product analysis.
- Interactive charts and visualizations.

### 🔍 4. Data Profiling and Quality Analysis

- Table profiling.
- Missing-value detection.
- Duplicate-row detection.
- Business duplicate detection.
- Descriptive statistics.
- Numeric and categorical analysis.
- Data quality insights.

### 🔌 5. Model Context Protocol (MCP)

- SQL Server MCP tools.
- Analytics MCP tools.
- AI agent and MCP client integration.
- Structured tool execution.
- Separation of AI reasoning and database operations.

### 📄 6. Report Generation

- Analytical report generation.
- PDF report support.
- Excel report support.
- Structured analysis results.

### 🔐 7. SQL Security

- SQL query validation.
- Read-only analytical execution.
- Restriction of unsafe SQL operations.
- Environment-based configuration.

---

# 📸 NEXUS AI – Project Screenshot Outputs

Explore the actual application outputs, dashboard visualizations, business intelligence reports, and AI analyst interface.

### 1. Complete Dashboard Overview

![NEXUS AI Full Dashboard](project-screenshot-outputs/01-full-dashboard.png)

### 2. Business Intelligence Dashboard

![Business Intelligence Dashboard](project-screenshot-outputs/02-dashboard.png)

### 3. Revenue and Order Trends

![Revenue Trends](project-screenshot-outputs/03-revenue-trends.png)

### 4. Revenue Distribution Analysis

![Revenue Distribution](project-screenshot-outputs/04-revenue-distribution.png)

### 5. Top Performers Analysis

![Top Performers](project-screenshot-outputs/05-top-performers.png)

### 6. Customer and Order Analysis

![Customer Orders](project-screenshot-outputs/06-customer-orders.png)

### 7. Product and Country Analysis

![Product and Country Analysis](project-screenshot-outputs/07-product-country.png)

### 8. AI Database Analyst

![AI Database Analyst](project-screenshot-outputs/08-ai-analyst.png)

---

## 🏗️ System Architecture

```text
                    USER
                      |
                      v
             STREAMLIT FRONTEND
                      |
                      v
                FASTAPI BACKEND
                      |
                      v
              NEXUS AI AGENT
                      |
                 OLLAMA LLM
                 QWEN2.5:7B
                      |
                      v
                 MCP CLIENT
                      |
             +--------+--------+
             |                 |
             v                 v
       SQL SERVER MCP     ANALYTICS MCP
             |                 |
             v                 v
        SQL SERVER       DATA ANALYSIS
          DATABASE          TOOLS
             |                 |
             +--------+--------+
                      |
                      v
               RESULTS & INSIGHTS
                      |
                      v
               STREAMLIT UI
```

---

## 🛠️ Technology Stack

| Category | Technologies |
|---|---|
| Programming Language | Python |
| AI Model | Ollama – Qwen2.5:7B |
| AI Integration | Ollama Python Client |
| Agent Communication | Model Context Protocol (MCP) |
| Backend | FastAPI |
| Frontend | Streamlit |
| Database | Microsoft SQL Server |
| Database Connectivity | SQLAlchemy |
| Data Analysis | Pandas |
| Visualization | Plotly / Streamlit Charts |
| Reporting | PDF and Excel |
| API Server | Uvicorn |
| Version Control | Git and GitHub |

---

## 📂 Project Structure

```text
ai-database-analyst-mcp/
│
├── agents/
│   ├── ollama_agent.py
│   ├── prompts.py
│   └── tool_executor.py
│
├── backend/
│   ├── main.py
│   ├── routes/
│   └── services/
│
├── database/
│   ├── connection.py
│   ├── create_database.py
│   ├── create_tables.py
│   ├── sample_sales.sql
│   └── schema_discovery.py
│
├── frontend/
│   └── streamlit_app.py
│
├── mcp_client/
│   └── client.py
│
├── mcp_servers/
│   ├── sql_server/
│   │   └── server.py
│   └── analytics/
│       └── server.py
│
├── reports/
│   └── report_generator.py
│
├── security/
│   └── sql_validator.py
│
├── semantic_model/
│   └── model_builder.py
│
├── project-screenshot-outputs/
│   ├── 01-full-dashboard.png
│   ├── 02-dashboard.png
│   ├── 03-revenue-trends.png
│   ├── 04-revenue-distribution.png
│   ├── 05-top-performers.png
│   ├── 06-customer-orders.png
│   ├── 07-product-country.png
│   └── 08-ai-analyst.png
│
├── tests/
│
├── generated_reports/
│
├── demo/
│   └── nexus-ai-demo.mp4
│
├── requirements.txt
├── .gitignore
└── README.md
```

---

## 🗃️ Database Design

NEXUS AI uses Microsoft SQL Server with the database:

`AIAnalystDB`

### Database Tables

| Table | Description |
|---|---|
| Customers | Customer details, city, and country |
| Products | Product names, categories, and prices |
| Orders | Customer orders and order dates |
| OrderItems | Product quantities and order item prices |

### Database Relationships

```text
Customers
    |
    | CustomerID
    |
    v
  Orders
    |
    | OrderID
    |
    v
 OrderItems
    |
    | ProductID
    |
    v
 Products
```

### Revenue Calculation

Revenue is calculated using the quantity and unit price of each order item.

```sql
SELECT
    SUM(oi.Quantity * oi.UnitPrice) AS TotalRevenue
FROM dbo.OrderItems AS oi;
```

---

## ⚙️ Installation and Setup

Follow these steps to run NEXUS AI locally.

### 1. Clone the Repository

```bash
git clone https://github.com/Munjampraveen143/nexus-ai-database-analyst.git

cd ai-database-analyst-mcp
```

### 2. Create a Virtual Environment

```bash
python -m venv .venv
```

Activate the environment in Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Install Ollama

Download Ollama:

https://ollama.com/download

Pull the required model:

```bash
ollama pull qwen2.5:7b
```

Verify the model:

```bash
ollama list
```

Ensure Ollama is running locally.

### 5. Configure SQL Server

Create or configure the SQL Server database:

```text
Database Name: AIAnalystDB
```

Configure your local `.env` file using the environment variable names required by your application.

Example:

```env
OLLAMA_MODEL=qwen2.5:7b
OLLAMA_BASE_URL=http://localhost:11434

DB_SERVER=YOUR_SQL_SERVER
DB_NAME=AIAnalystDB
DB_USERNAME=YOUR_USERNAME
DB_PASSWORD=YOUR_PASSWORD
DB_DRIVER=ODBC Driver 17 for SQL Server
```

**Security:** Replace the placeholders with your actual configuration. Never upload `.env` or real credentials to GitHub.

### 6. Start the FastAPI Backend

Open a new terminal in the project directory.

```bash
uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

Backend:

http://127.0.0.1:8000

API Documentation:

http://127.0.0.1:8000/docs

### 7. Start the Streamlit Frontend

Open another terminal.

Activate the virtual environment:

```powershell
.\.venv\Scripts\Activate.ps1
```

Run:

```bash
streamlit run frontend/streamlit_app.py
```

Frontend:

http://localhost:8501

---

## 🎥 Project Demo

Watch the NEXUS AI application demonstration.

[▶️ Watch NEXUS AI Demo Video](demo/nexus-ai-demo.mp4)

---

## 🔒 Security Considerations

- Store credentials in environment variables.
- Never commit `.env` files.
- Validate AI-generated SQL queries.
- Restrict database permissions.
- Prefer read-only permissions for analytical operations.
- Avoid exposing sensitive database information in application logs.

---

## 🚀 Future Enhancements

- Advanced AI-driven business insights.
- More natural-language analytical capabilities.
- Enhanced automatic chart recommendations.
- Advanced anomaly detection.
- Additional database integrations.
- Query performance monitoring.
- Advanced reporting and visualization capabilities.

---

## 👨‍💻 Author

**Praveen Kumar M**

Aspiring Data Analyst | Python | SQL | Power BI | Machine Learning | AI

**GitHub:**  
https://github.com/Munjampraveen143

**LinkedIn:**  
https://linkedin.com/in/munjam-praveen-kumar-5a9023355

---

## ⭐ Support

If you find this project useful, consider giving the repository a ⭐ on GitHub.

**NEXUS AI – Turning Natural Language into Database Intelligence.**