
# AI Database Analyst MCP

An AI-powered database analyst using:

- Python
- Ollama Qwen2.5 7B
- Model Context Protocol
- Microsoft SQL Server
- FastAPI
- Streamlit
- Pandas

## Features

- Automatic database schema discovery
- Table relationship discovery
- Natural language to SQL
- Read-only SQL execution
- Data profiling
- Missing value detection
- Duplicate detection
- Descriptive statistics
- MCP tool calling through Ollama

## Requirements

- Python 3.11
- Microsoft SQL Server
- Microsoft ODBC Driver 18
- Ollama

## Installation

```powershell
py -3.11 -m venv .venv

.\.venv\Scripts\Activate.ps1

pip install -r requirements.txt

ollama pull qwen2.5:7b
```

Configure your .env file.

Run the backend:

```powershell
uvicorn backend.main:app --reload --port 8000
```

Run the frontend in another terminal:

```powershell
streamlit run frontend/streamlit_app.py
```

Run tests:

```powershell
pytest -v
```
