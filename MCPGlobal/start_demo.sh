#!/bin/bash

echo "🚀 Starting RestaurantSync Demo System"
echo "======================================"

# Set environment variables for demo
export ANTHROPIC_API_KEY="demo_key_123"
export DESCOPE_PROJECT_ID="demo_project_123"
export REDIS_URL="redis://localhost:6379"
export DATABASE_URL="postgresql://user:pass@localhost:5432/restaurantsync"

echo "📋 Environment variables set for demo mode"
echo ""

# Check if Redis is running
if ! redis-cli ping > /dev/null 2>&1; then
    echo "⚠️  Redis is not running. Starting Redis..."
    redis-server --daemonize yes
    sleep 2
fi

echo "✅ Redis is running"

# Run the demo script
echo ""
echo "🎯 Running RestaurantSync Demo..."
python3 demo_simple.py

echo ""
echo "🌐 Starting API Server..."
echo "📖 API Documentation available at: http://localhost:8000/docs"
echo "🔗 Health check: http://localhost:8000/health"
echo ""

# Start the API server
uvicorn api.main:app --reload --host 0.0.0.0 --port 8000
