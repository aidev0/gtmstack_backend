#!/bin/bash

echo "🚀 Starting Backend Server..."

# Kill any existing process on port 8000
echo "Killing any existing process on port 8000..."
lsof -ti:8000 | xargs kill -9 2>/dev/null || true

# Clear all Python cache
echo "Clearing Python cache..."
find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
find . -type f -name "*.pyc" -delete 2>/dev/null || true
find . -type f -name "*.pyo" -delete 2>/dev/null || true

# Activate virtual environment
source venv/bin/activate

# Using SQLite database (gtmstack.db)
echo "✅ Using SQLite database: gtmstack.db"

# Run the FastAPI server
echo "Starting FastAPI server on http://localhost:8000..."
python main.py
