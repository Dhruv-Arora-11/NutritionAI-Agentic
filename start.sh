#!/usr/bin/env bash
# Production entrypoint (Render): runs the MCP tool server and the FastAPI app
# in one container. The API reaches the MCP server at http://localhost:8000/sse.
set -e
cd "$(dirname "$0")/app"

# 0. The database: DATABASE_URL if it answers, else a Postgres bundled with the app (postgre/local_db.py),
#    so the demo works with no paid or expiring database.
DATABASE_URL="$(python postgre/local_db.py | tail -n 1)"
export DATABASE_URL

# 1. MCP tool server (internal only, port 8000)
python mcp_server/server.py &
MCP_PID=$!

# Wait until the MCP server is accepting connections (max ~30s)
for i in $(seq 1 30); do
  if python -c "import socket; socket.create_connection(('127.0.0.1', 8000), 1)" 2>/dev/null; then
    echo "MCP server is up"
    break
  fi
  sleep 1
done

# If the MCP server dies, stop the container so Render restarts it
trap 'kill $MCP_PID 2>/dev/null' EXIT

# 2. Public FastAPI app on Render's $PORT
exec uvicorn api.server:app --host 0.0.0.0 --port "${PORT:-8001}"
