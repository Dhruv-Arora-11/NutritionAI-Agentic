from fastapi import APIRouter, HTTPException
from api.schemas import ProfileResponse

router = APIRouter()


@router.get("/profile/{user_name}", response_model=ProfileResponse)
async def get_profile(user_name: str):
    try:
        from postgre.identity import get_db_connection
        conn = get_db_connection()
        if not conn:
            raise HTTPException(status_code=503, detail="Database unavailable")
        cur = conn.cursor()
        cur.execute(
            "SELECT height, weight, goal, diet_preference FROM user_profiles WHERE user_name = %s",
            (user_name,)
        )
        row = cur.fetchone()
        cur.close()
        conn.close()
        if not row:
            raise HTTPException(status_code=404, detail="User not found")
        return ProfileResponse(
            user_name=user_name,
            height=row[0],
            weight=row[1],
            goal=row[2],
            diet_preference=row[3]
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
