"""Applies the SQL files in migrations/ that the database has not run yet, in name order.
Needs DATABASE_URL and the psql client. The deploy workflow runs this before it deploys."""
import os
import pathlib
import subprocess
import sys


def psql(*args):
    command = ["psql", os.environ["DATABASE_URL"], "-v", "ON_ERROR_STOP=1", "-qAt", *args]
    return subprocess.run(command, check=True, capture_output=True, text=True).stdout


def main():
    psql("-c", "CREATE TABLE IF NOT EXISTS schema_migrations (name text PRIMARY KEY)")
    done = set(psql("-c", "SELECT name FROM schema_migrations").split())
    for path in sorted(pathlib.Path(__file__).parent.glob("migrations/*.sql")):
        if path.stem not in done:
            print(f"Running migration {path.stem}", flush=True)
            psql("-f", str(path), "-c", f"INSERT INTO schema_migrations VALUES ('{path.stem}')")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        sys.exit(error.stderr.strip() or 1)
