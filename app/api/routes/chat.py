import sys
import os
import asyncio
from fastapi import APIRouter, HTTPException
from typing import Any, Dict

# The graph module lives in the app/ directory
# sys.path is set up in api/server.py
from api.schemas import ChatRequest, ChatResponse
from api.session_store import get_session, update_session

router = APIRouter()


def _get_graph():
    """Lazy import of the compiled graph to avoid circular imports."""
    try:
        import main as main_module
        return main_module.app
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Graph not available: {str(e)}")


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """Send a message to the NutritionAI agent and get a response."""
    try:
        graph = _get_graph()
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Graph initialization failed: {str(e)}")

    # Load existing session state
    session_state = get_session(request.session_id)

    # Build the input state for this turn
    # Merge: session state (persistent) + request overrides
    input_state: Dict[str, Any] = {
        "messages": session_state.get("messages", []),
        "user_input": request.message,
        "user_name": request.user_name or session_state.get("user_name"),
        "height": request.height or session_state.get("height"),
        "weight": request.weight or session_state.get("weight"),
        "goal": request.goal or session_state.get("goal"),
        "diet_preference": request.diet_preference or session_state.get("diet_preference"),
        "age": request.age or session_state.get("age"),
        "gender": request.gender or session_state.get("gender"),
    }
    # Remove None values
    input_state = {k: v for k, v in input_state.items() if v is not None}
    if "messages" not in input_state:
        input_state["messages"] = []

    try:
        # Collect all state updates from the stream
        final_state: Dict[str, Any] = {}
        async for event in graph.astream(input_state):
            for node_name, node_output in event.items():
                if isinstance(node_output, dict):
                    # Filter None values
                    filtered = {k: v for k, v in node_output.items() if v is not None}
                    final_state.update(filtered)

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Agent execution failed: {str(e)}"
        )

    # Persist updated state to session
    update_session(request.session_id, final_state)

    # Build response from final state
    final_response = final_state.get("final_response", "")
    if not final_response:
        seven_day = final_state.get("seven_day_plan")
        if seven_day:
            final_response = seven_day
        else:
            final_response = "I processed your request. Please provide more details."

    return ChatResponse(
        session_id=request.session_id,
        response=final_response,
        intent=final_state.get("intent"),
        bmi_result=final_state.get("bmi_result"),
        daily_calories=final_state.get("daily_calories"),
        seven_day_plan=final_state.get("seven_day_plan"),
        safety_report=final_state.get("safety_report"),
        user_name=final_state.get("user_name"),
        goal=final_state.get("goal"),
        diet_preference=final_state.get("diet_preference"),
        height=final_state.get("height"),
        weight=final_state.get("weight"),
    )


@router.delete("/chat/{session_id}")
async def clear_session_endpoint(session_id: str):
    """Clear a conversation session."""
    from api.session_store import clear_session
    clear_session(session_id)
    return {"status": "cleared", "session_id": session_id}
