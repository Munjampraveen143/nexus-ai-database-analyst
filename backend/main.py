
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.routes.analyst import router as analyst_router
from backend.routes.dashboard import router as dashboard_router


# ============================================================
# APPLICATION CONFIGURATION
# ============================================================

app = FastAPI(
    title="Nexus AI - Database Intelligence",
    description=(
        "AI-powered Database Analyst using Ollama, "
        "SQL Server, FastAPI, and Model Context Protocol (MCP)."
    ),
    version="1.0.0"
)


# ============================================================
# CORS CONFIGURATION
# ============================================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:8501",
        "http://127.0.0.1:8501"
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "Authorization"]
)


# ============================================================
# REGISTER API ROUTES
# ============================================================

app.include_router(analyst_router)
app.include_router(dashboard_router)


# ============================================================
# ROOT ENDPOINT
# ============================================================

@app.get("/", tags=["System"])
async def root():
    return {
        "application": "Nexus AI - Database Intelligence",
        "status": "running",
        "version": "1.0.0",
        "architecture": {
            "frontend": "Streamlit",
            "backend": "FastAPI",
            "database": "Microsoft SQL Server",
            "ai_model": "Ollama Qwen2.5:7B",
            "communication": "Model Context Protocol"
        },
        "available_endpoints": {
            "health": "/health",
            "api_documentation": "/docs",
            "ai_analyst": "/api/analyst/ask",
            "dashboard": "/api/dashboard/overview"
        }
    }


# ============================================================
# HEALTH CHECK
# ============================================================

@app.get("/health", tags=["System"])
async def health():
    return {
        "status": "healthy",
        "backend": "running",
        "api": "available"
    }


# ============================================================
# APPLICATION INFORMATION
# ============================================================

@app.get("/api/info", tags=["System"])
async def application_info():
    return {
        "application": "Nexus AI",
        "description": "AI Database Intelligence Platform",
        "modules": [
            "AI Database Analyst",
            "Overall Dashboard",
            "Data Analytics",
            "SQL Insights",
            "Execution Monitor",
            "Reports"
        ],
        "database": "AIAnalystDB",
        "database_type": "Microsoft SQL Server",
        "ai_provider": "Ollama",
        "mcp_servers": [
            "SQL MCP Server",
            "Analytics MCP Server"
        ]
    }
