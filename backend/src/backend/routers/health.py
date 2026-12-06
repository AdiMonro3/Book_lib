from fastapi import APIRouter, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from backend.db import SessionDep
from backend.schemas import ErrorMessage, HealthStatus

router = APIRouter(prefix="/api/health", tags=["health"])


@router.get(
    "",
    responses={
        503: {"model": ErrorMessage, "description": "PostgreSQL can't be reached"}
    },
)
def health(session: SessionDep) -> HealthStatus:
    """Check that the API is running and can talk to PostgreSQL."""
    try:
        session.execute(text("SELECT 1"))
    except OperationalError:
        raise HTTPException(status_code=503, detail="Database connection failed")
    return HealthStatus(status="ok", database="ok")
