#!/bin/bash

# CyberShield 360 Backend Startup Script

echo "🛡️ CyberShield 360 - Backend Server"
echo "=================================="
echo ""

# Check if .env exists
if [ ! -f .env ]; then
    echo "❌ .env file not found!"
    echo "Creating .env from template..."
    cp .env.example .env
    echo "⚠️  Please edit .env with your MongoDB URI and JWT_SECRET"
    echo ""
fi

# Check if venv exists
if [ ! -d "venv" ]; then
    echo "📦 Creating virtual environment..."
    python3 -m venv venv
    source venv/bin/activate
    
    echo "📥 Installing dependencies..."
    pip install -r requirements.txt
else
    source venv/bin/activate
    echo "✓ Virtual environment activated"
fi

echo ""
echo "🚀 Starting Flask server..."
echo ""
echo "Server will run on: http://localhost:5000"
echo "API Docs: http://localhost:5000/api/health"
echo ""
echo "Press Ctrl+C to stop the server"
echo ""

python app.py
