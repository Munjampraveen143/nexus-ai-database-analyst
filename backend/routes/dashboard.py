
from fastapi import APIRouter, HTTPException

from backend.services.dashboard_service import dashboard_service

router = APIRouter(
    prefix="/api/dashboard",
    tags=["Dashboard"]
)


@router.get("/overview")
async def get_dashboard_overview():
    try:
        return await dashboard_service.get_overview()

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Dashboard error: {str(exc)}"
        )
