# 🚀 NEXUS AI – Intelligent AI-Powered Database Analyst

### AI Agents | Model Context Protocol (MCP) | Ollama | SQL Server | Real-Time Business Intelligence

NEXUS AI is an intelligent AI-powered database analyst designed to transform how users interact with business databases.

It combines **Large Language Models (LLMs), AI Agents, Model Context Protocol (MCP), SQL Server, and Data Analytics** to enable users to ask business questions in natural language, generate SQL queries, execute database operations, and receive meaningful analytical insights.

The platform also provides an interactive business intelligence dashboard for monitoring important business metrics, analyzing performance, and exploring data-driven insights.

---

## 🎥 Project Demonstration

Watch NEXUS AI in action:

## 🎥 Project Demonstration

[▶ Watch NEXUS AI – Full Project Demonstration](demo/nexus-ai-demo.mp4)

The demonstration covers the interactive dashboard, AI-powered database analysis, natural-language SQL generation, query execution, and business insights.

---

## 🌟 Key Features

### 1. 📊 Overall Business Intelligence Dashboard

A centralized dashboard for monitoring business performance.

- Total revenue and order metrics.
- Customer and product performance.
- Revenue and order trends.
- Top-performing customers.
- Top-performing products.
- Category-level analysis.
- Country and regional performance.
- Interactive charts and visualizations.
- Business performance KPIs.

### 2. 🔄 Automatic Dashboard Refresh

Keep business analytics updated as database records change.

- Automatic dashboard refresh every 30 seconds.
- Manual refresh option.
- Updated KPI metrics after refreshing.
- Dynamic charts and visualizations.
- Newly inserted database records reflected in dashboard queries.

### 3. 🤖 AI-Powered Database Analyst

Interact with business databases using natural language.

Example questions:

- Show the top 5 customers by total revenue.
- Which products generate the highest revenue?
- What is the total number of orders?
- Show sales by country.
- Compare product category performance.
- Identify the highest-performing cities.

Capabilities:

- Natural-language question understanding.
- Database schema discovery.
- Dynamic SQL query generation.
- SQL query execution.
- Actual database result retrieval.
- Business-focused analytical explanations.

### 4. ⚡ Model Context Protocol (MCP) Integration

Uses MCP to connect AI agents with database and analytics tools.

- SQL MCP server integration.
- Analytics MCP server integration.
- Dynamic tool discovery.
- Tool-based execution workflows.
- Hybrid SQL and analytics execution.

### 5. 🔍 Advanced Data Analytics

Provides analytical tools for understanding database quality and structure.

- Data profiling.
- Missing-value detection.
- Duplicate record detection.
- Descriptive statistics.
- Categorical column analysis.
- Numerical column analysis.
- Text quality analysis.
- Date column analysis.
- Data quality scoring.

### 6. 🧠 Intelligent SQL Analysis

- Automatically generates SQL queries.
- Executes queries against Microsoft SQL Server.
- Displays generated SQL.
- Shows actual query results.
- Provides business insights.
- Supports database relationships and JOIN discovery.
- Uses SQL validation before execution.

### 7. 📑 Reports Center

- Generate analytical reports.
- Export reports in PDF format.
- Export analytical results to Excel.
- Review database analysis outputs.

---

## 🏗️ System Architecture

NEXUS AI uses a modular architecture connecting the user interface, backend services, AI agent, MCP servers, and SQL Server.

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
             AI DATABASE AGENT
                    |
              OLLAMA LLM
              QWEN 2.5:7B
                    |
                    v
           MCP TOOL INTEGRATION
                    |
           +--------+--------+
           |                 |
           v                 v
       SQL MCP          ANALYTICS MCP
           |                 |
           v                 v
      SQL TOOLS         ANALYTICS TOOLS
           |                 |
           +--------+--------+
                    |
                    v
              SQL SERVER
                    |
                    v
          BUSINESS DATA & INSIGHTS
```

### Application Workflow

1. User submits a business question.
2. AI agent understands the question.
3. Database schema and relationships are discovered.
4. The agent selects the appropriate MCP tools.
5. SQL or analytics operations are executed.
6. Results are retrieved from the database.
7. AI generates meaningful business explanations.
8. Results are displayed through the application.

---

## 🛠️ Technology Stack

| Category | Technologies |
|---|---|
| Programming Language | Python |
| Large Language Model | Ollama – Qwen 2.5:7B |
| AI Integration | Model Context Protocol (MCP) |
| Backend | FastAPI |
| Frontend | Streamlit |
| Database | Microsoft SQL Server |
| Database Connectivity | SQLAlchemy |
| Data Processing | Pandas |
| SQL Execution | SQL Server T-SQL |
| API Communication | REST API |

---

## 📁 Project Structure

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
│   │   ├── analyst.py
│   │   └── dashboard.py
│   └── services/
│       ├── analyst_service.py
│       └── dashboard_service.py
│
├── database/
│   ├── connection.py
│   ├── create_database.py
│   ├── create_tables.py
│   ├── schema_discovery.py
│   └── sample_sales.sql
│
├── frontend/
│   └── streamlit_app.py
│
├── mcp_client/
│   └── client.py
│
├── mcp_servers/
│   ├── analytics/
│   │   └── server.py
│   └── sql_server/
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
├── tests/
│
├── demo/
│   └── nexus-ai-demo.mp4
│
├── requirements.txt
├── README.md
└── .gitignore
```

---

## ⚙️ Installation and Setup

### Prerequisites

Install the following:

- Python 3.12+
- Microsoft SQL Server
- SQL Server Management Studio (SSMS)
- Microsoft ODBC Driver 18 for SQL Server
- Ollama
- Git

### Step 1: Clone the repository

```bash
git clone https://github.com/Munjampraveen143/nexus-ai-database-analyst.git

cd nexus-ai-database-analyst
```

### Step 2: Create a virtual environment

```bash
python -m venv .venv
```

Activate it on Windows:

```powershell
.venv\Scripts\activate
```

### Step 3: Install dependencies

```bash
pip install -r requirements.txt
```

### Step 4: Configure Ollama

Install Ollama and download the model:

```bash
ollama pull qwen2.5:7b
```

Start the Ollama service and verify that it is running.

### Step 5: Configure SQL Server

Create the SQL Server database and configure your local database connection settings.

Keep database credentials and connection strings in your local environment configuration. Never commit passwords or secrets to GitHub.

Use the provided database scripts to create and populate the required tables.

### Step 6: Start the application

Start the FastAPI backend:

```bash
uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

Open another terminal, activate the virtual environment, and start Streamlit:

```bash
streamlit run frontend/streamlit_app.py
```

Open the frontend:

```text
http://localhost:8501
```

Backend API:

```text
http://127.0.0.1:8000
```

---

## 🔐 Security and Reliability

- SQL query validation before execution.
- Read-only SQL execution workflow.
- Environment-based configuration.
- Database credentials excluded from source control.
- Configurable query row limits.
- Modular MCP tool execution.

---

## 🎯 Project Objectives

NEXUS AI aims to make business intelligence more accessible by combining AI-powered database interaction with interactive analytical dashboards.

The project focuses on:

- Simplifying database analysis.
- Reducing repetitive manual SQL work.
- Enabling natural-language business queries.
- Improving access to business metrics.
- Supporting data-driven decision-making.
- Connecting AI agents with real-world database systems.

---

## 👨‍💻 Developer

**Praveen Kumar Munjam**

Aspiring AI Engineer | Data Analyst | Data Scientist | Machine Learning Engineer

Areas of Interest:

- Artificial Intelligence
- Generative AI
- AI Agents and MCP
- Machine Learning
- Python and SQL
- Data Analytics
- Business Intelligence

GitHub: [Munjampraveen143](https://github.com/Munjampraveen143)

LinkedIn: [Connect with me](https://www.linkedin.com/in/munjam-praveen-kumar-5a9023355/)

---

## ⭐ Support

If you find this project interesting, consider giving the repository a ⭐ on GitHub.

Feedback, suggestions, and contributions are welcome!

**Building intelligent solutions from data with AI. 🚀**
