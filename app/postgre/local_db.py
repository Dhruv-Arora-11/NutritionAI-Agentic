"""Chooses the database the app uses; start.sh runs this first and exports the URL it prints.

DATABASE_URL is used when it answers. Otherwise (not set, or its database is gone: Render deletes free
Postgres databases after 30 days, which took the live demo down in Dec 2026) a Postgres bundled with the
app (pgserver) is started inside the container, so the demo always works and costs nothing.
Its data is kept only while the container lives: a redeploy or restart starts it empty.
"""
import os
import sys

import psycopg2


def log(message):
    # stdout carries only the URL (start.sh reads it); messages go to stderr.
    print(f"[database] {message}", file=sys.stderr)


def reachable(url):
    try:
        psycopg2.connect(url, connect_timeout=8).close()
        return True
    except Exception as error:
        log(f"DATABASE_URL does not answer ({type(error).__name__}); using the bundled Postgres")
        return False


def main():
    url = os.getenv("DATABASE_URL")
    if url and reachable(url):
        log("using DATABASE_URL")
        print(url)
        return

    import pgserver

    data_dir = os.getenv("LOCAL_PGDATA", "/tmp/nutrition_pgdata")
    os.makedirs(os.path.dirname(os.path.abspath(data_dir)), exist_ok=True)
    # cleanup_mode=None keeps Postgres running after this script exits, for the API and tool server.
    server = pgserver.get_server(data_dir, cleanup_mode=None)
    log(f"bundled Postgres started in {data_dir}")
    print(server.get_uri())


if __name__ == "__main__":
    main()
