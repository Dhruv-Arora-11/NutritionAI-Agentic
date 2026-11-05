"""Run the NutritionAI FastAPI server on port 8001."""
import sys
import os

# Insert app/ directory into path
_app_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _app_dir not in sys.path:
    sys.path.insert(0, _app_dir)

import uvicorn

if __name__ == "__main__":
    uvicorn.run(
        "api.server:app",
        host="0.0.0.0",
        port=8001,
        reload=False,
        log_level="info"
    )
