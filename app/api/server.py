import sys
import os

# CRITICAL: The existing agent code uses relative imports like:
#   from agent_state import AgentState
#   from agents.extractor import extractor_node
#   from postgre.identity import get_db_connection
# All these assume the 'app/' directory is the root.
# We insert it at the front of sys.path.
_app_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _app_dir not in sys.path:
    sys.path.insert(0, _app_dir)

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from api.routes import chat as chat_routes
from api.routes import health as health_routes
from api.routes import profile as profile_routes


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize the database on startup
    try:
        from postgre.identity import init_db
        init_db()
        print("✅ Database initialized")
    except Exception as e:
        print(f"⚠️ DB init warning: {e}")
    yield
    print("🔴 Shutting down NutritionAI API")


app = FastAPI(
    title="NutritionAI API",
    description="FastAPI wrapper for the NutritionAI LangGraph multi-agent system",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS — allow Flutter Web on any localhost port during development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount routers
app.include_router(health_routes.router, tags=["Health"])
app.include_router(chat_routes.router, prefix="/api/v1", tags=["Chat"])
app.include_router(profile_routes.router, prefix="/api/v1", tags=["Profile"])


@app.get("/")
async def root():
    return {"message": "NutritionAI API is running", "docs": "/docs"}
