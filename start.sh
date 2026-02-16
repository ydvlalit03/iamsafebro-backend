#!/bin/bash
set -e

# Run database migrations
python -c "
from app.database import engine, Base
Base.metadata.create_all(bind=engine)
print('Database tables created/verified.')
"

# Start the server
exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}
