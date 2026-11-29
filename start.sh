#!/bin/bash
# ==============================================================================
# Production-Ready AI Customer Voice Agent - Startup Script (Mac / Linux)
# ==============================================================================

set -e

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$PROJECT_DIR"

echo "=========================================================="
echo "  🚀 Starting Production AI Customer Voice Agent"
echo "=========================================================="

# 1. Environment file check
if [ ! -f .env ]; then
    echo "⚠️  No .env file found. Creating one from .env.example..."
    cp backend/.env.example .env 2>/dev/null || cp .env.example .env
    echo "✅ .env created. You can edit your API keys in .env at any time."
fi

# 2. Virtual Environment check
if [ ! -d "venv" ]; then
    echo "📦 Creating Python virtual environment..."
    python3 -m venv venv
    echo "⬇️  Installing dependencies..."
    ./venv/bin/pip install -r backend/requirements.txt
fi

# 3. Export Python path
export PYTHONPATH="$PROJECT_DIR"

echo "----------------------------------------------------------"
echo "🌐 Dashboard URL:    http://localhost:8000/dashboard"
echo "📋 API Health Check: http://localhost:8000/health"
echo "📖 Swagger API Docs: http://localhost:8000/docs"
echo "----------------------------------------------------------"
echo "📞 Twilio Webhook URL: http://<your-ngrok-url>/voice"
echo "=========================================================="
echo "Starting FastAPI / Uvicorn server..."

./venv/bin/uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --reload
