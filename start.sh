#!/bin/bash
set -e

echo "Starting IamSafeBro backend..."

# Wait for database to be ready, then create tables
python -c "
import time
from sqlalchemy import text

for i in range(5):
    try:
        from app.database import engine, Base
        with engine.connect() as conn:
            conn.execute(text('SELECT 1'))
        Base.metadata.create_all(bind=engine)
        print('Database tables created/verified.')
        break
    except Exception as e:
        print(f'DB not ready (attempt {i+1}/5): {e}')
        time.sleep(3)
"

# Start the server
exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}
