"""Entrypoint for Render deployment."""
import os
import sys
import subprocess


def init_db():
    """Try to create tables, but don't crash if DB isn't ready."""
    try:
        from app.database import engine, Base
        from sqlalchemy import text
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        # Import all models
        from app.models import user, deal, payment, milestone, deliverable, message, dispute, review  # noqa
        Base.metadata.create_all(bind=engine)
        print("Database tables created/verified.")
    except Exception as e:
        print(f"WARNING: Could not initialize DB: {e}")
        print("App will start anyway - DB will be retried on first request.")


if __name__ == "__main__":
    init_db()
    port = os.environ.get("PORT", "8000")
    sys.exit(subprocess.call([
        sys.executable, "-m", "uvicorn",
        "app.main:app",
        "--host", "0.0.0.0",
        "--port", port,
    ]))
