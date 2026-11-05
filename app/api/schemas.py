from pydantic import BaseModel
from typing import Optional, Dict, Any, List


class ChatRequest(BaseModel):
    message: str
    session_id: str  # UUID string, frontend generates this
    user_name: Optional[str] = None
    height: Optional[float] = None
    weight: Optional[float] = None
    goal: Optional[str] = None
    diet_preference: Optional[str] = None
    age: Optional[int] = None
    gender: Optional[str] = None


class ChatResponse(BaseModel):
    session_id: str
    response: str
    intent: Optional[str] = None
    bmi_result: Optional[float] = None
    daily_calories: Optional[float] = None
    seven_day_plan: Optional[str] = None
    safety_report: Optional[Dict[str, Any]] = None
    user_name: Optional[str] = None
    goal: Optional[str] = None
    diet_preference: Optional[str] = None
    height: Optional[float] = None
    weight: Optional[float] = None
    error: Optional[str] = None


class HealthResponse(BaseModel):
    status: str
    mcp_server: str
    database: str


class ProfileResponse(BaseModel):
    user_name: str
    height: Optional[float]
    weight: Optional[float]
    goal: Optional[str]
    diet_preference: Optional[str]
