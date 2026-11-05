import httpx
from fastapi import APIRouter
from api.schemas import HealthResponse

router = APIRouter()


@router.get("/health", response_model=HealthResponse)
async def health_check():
    # Check MCP server
    mcp_status = "unknown"
    try:
        async with httpx.AsyncClient(timeout=2.0) as client:
            # /sse is a never-ending stream: read only the status line.
            async with client.stream("GET", "http://localhost:8000/sse") as r:
                mcp_status = "reachable" if r.status_code < 500 else "error"
    except Exception:
        mcp_status = "unreachable"

    # Check database
    db_status = "unknown"
    try:
        import sys, os
        from postgre.identity import get_db_connection
        conn = get_db_connection()
        if conn:
            conn.close()
            db_status = "connected"
        else:
            db_status = "unavailable"
    except Exception as e:
        db_status = f"error: {str(e)}"

    return HealthResponse(
        status="ok",
        mcp_server=mcp_status,
        database=db_status
    )
