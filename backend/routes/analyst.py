
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from backend.services.analyst_service import analyst_service

router = APIRouter(prefix="/api/analyst", tags=["AI Analyst"])


class AnalystRequest(BaseModel):
    question: str = Field(
        min_length=1,
        max_length=5000
    )


@router.post("/ask")
async def ask_analyst(request: AnalystRequest):

    try:
        result = await analyst_service.process_question(
            request.question
        )

        return result

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc)
        )

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"AI Analyst error: {str(exc)}"
        )
