#!/bin/bash

# Arabic Translation MCP - Service Startup Script (Fixed)
# Starts all microservices in the correct order

echo "🚀 Starting Arabic Translation MCP Services..."

# Kill any existing processes
echo "🛑 Stopping existing services..."
pkill -f "python.*main" 2>/dev/null
sleep 2

# Activate virtual environment
echo "📦 Activating virtual environment..."
source venv/bin/activate

# Start MCP Core (Port 8000)
echo "🔧 Starting MCP Core..."
python -m mcp_core.main &
MCP_CORE_PID=$!
sleep 3

# Start Ingestion Service (Port 8001)
echo "📥 Starting Ingestion Service..."
python -m services.ingestion.main &
INGESTION_PID=$!
sleep 2

# Start OCR Service (Port 8002)
echo "🔍 Starting OCR Service..."
python -m services.ocr.main &
OCR_PID=$!
sleep 2

# Start Translation Service (Port 8004)
echo "🌐 Starting Translation Service..."
python -m services.translate.main &
TRANSLATION_PID=$!
sleep 2

# Start Review Service (Port 8005)
echo "✅ Starting Review Service..."
python -m services.review.main &
REVIEW_PID=$!
sleep 2

# Start UI Dashboard (Port 8003)
echo "🎨 Starting UI Dashboard..."
python -m ui.main &
UI_PID=$!
sleep 2

# Save PIDs for later cleanup
echo $MCP_CORE_PID > .mcp_core.pid
echo $INGESTION_PID > .ingestion.pid
echo $OCR_PID > .ocr.pid
echo $TRANSLATION_PID > .translation.pid
echo $REVIEW_PID > .review.pid
echo $UI_PID > .ui.pid

echo "✅ All services started!"
echo "📊 Service Status:"
echo "   MCP Core: http://localhost:8000"
echo "   Ingestion: http://localhost:8001"
echo "   OCR: http://localhost:8002"
echo "   UI Dashboard: http://localhost:8003"
echo "   Translation: http://localhost:8004"
echo "   Review: http://localhost:8005"

# Wait for user input to stop services
echo ""
echo "Press Ctrl+C to stop all services"
trap 'echo "🛑 Stopping services..."; kill $MCP_CORE_PID $INGESTION_PID $OCR_PID $TRANSLATION_PID $REVIEW_PID $UI_PID 2>/dev/null; rm -f .*.pid; echo "✅ All services stopped"; exit' INT

wait 