"""Entrypoint for Render deployment."""
import os
import time
import subprocess
import sys


def wait_for_db():
    """Wait for database to be ready and create tables."""
    for i in range(10):
        try:
            from app.database import engine, Base
            from sqlalchemy import text
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            # Import all models so they register with Base
            from app.models import user, deal, payment, milestone, deliverable, message, dispute, review  # noqa
            Base.metadata.create_all(bind=engine)
            print("Database tables created/verified.")
            return True
        except Exception as e:
            print(f"DB not ready (attempt {i+1}/10): {e}")
            time.sleep(3)
    print("WARNING: Could not connect to database, starting anyway...")
    return False


if __name__ == "__main__":
    wait_for_db()
    port = os.environ.get("PORT", "8000")
    subprocess.run([
        sys.executable, "-m", "uvicorn",
        "app.main:app",
        "--host", "0.0.0.0",
        "--port", port,
    ])
