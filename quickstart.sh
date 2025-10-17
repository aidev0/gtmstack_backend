#!/bin/bash

echo "🚀 Quick Start - Backend"

# Check if venv exists
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
fi

# Activate venv
source venv/bin/activate

# Install minimal requirements first
echo "Installing core dependencies..."
pip install -q fastapi uvicorn sqlalchemy "pydantic[email]" pydantic-settings python-dotenv httpx

echo "✅ Core packages installed"
echo "Starting server..."
python main.py
