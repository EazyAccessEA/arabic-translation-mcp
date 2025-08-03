#!/bin/bash

# MCP Arabic Translation System - Service Startup Script

set -e

echo "🚀 Starting MCP Arabic Translation System..."

# Activate virtual environment
source venv/bin/activate

# Kill any existing processes
echo "Stopping any existing services..."
pkill -f "python.*main.py" 2>/dev/null || true
pkill -f "uvicorn" 2>/dev/null || true
sleep 3

# Start MCP Core
echo "Starting MCP Core on port 8000..."
python -m mcp_core.main &
CORE_PID=$!
sleep 3

# Start Ingestion Service
echo "Starting Ingestion Service on port 8001..."
python -m services.ingestion.main &
INGESTION_PID=$!
sleep 3

# Start OCR Service
echo "Starting OCR Service on port 8002..."
python -m services.ocr.main &
OCR_PID=$!
sleep 3

# Start Translation Service
echo "Starting Translation Service on port 8004..."
python -m services.translate.main &
TRANSLATION_PID=$!
sleep 3

# Start Layout Service
echo "Starting Layout Service on port 8005..."
python -m services.layout.main &
LAYOUT_PID=$!
sleep 3

# Start Review Service
echo "Starting Review Service on port 8006..."
python -m services.review.main &
REVIEW_PID=$!
sleep 3

# Start UI Dashboard
echo "Starting UI Dashboard on port 8080..."
python -m ui.main &
UI_PID=$!
sleep 5

echo "All services started!"
echo "PIDs: Core=$CORE_PID, Ingestion=$INGESTION_PID, OCR=$OCR_PID, Translation=$TRANSLATION_PID, Layout=$LAYOUT_PID, Review=$REVIEW_PID, UI=$UI_PID"

# Test services
echo "Testing services..."
sleep 2
curl -s http://localhost:8000/health >/dev/null && echo " ✅ MCP Core" || echo " ❌ MCP Core"
curl -s http://localhost:8001/health >/dev/null && echo " ✅ Ingestion" || echo " ❌ Ingestion"
curl -s http://localhost:8002/health >/dev/null && echo " ✅ OCR" || echo " ❌ OCR"
curl -s http://localhost:8004/health >/dev/null && echo " ✅ Translation" || echo " ❌ Translation"
curl -s http://localhost:8005/health >/dev/null && echo " ✅ Layout" || echo " ❌ Layout"
curl -s http://localhost:8006/health >/dev/null && echo " ✅ Review" || echo " ❌ Review"
curl -s http://localhost:8080/health >/dev/null && echo " ✅ UI Dashboard" || echo " ❌ UI Dashboard"

echo ""
echo "Services are running on:"
echo "  MCP Core: http://localhost:8000"
echo "  Ingestion: http://localhost:8001"
echo "  OCR: http://localhost:8002"
echo "  Translation: http://localhost:8004"
echo "  Layout: http://localhost:8005"
echo "  Review: http://localhost:8006"
echo "  UI Dashboard: http://localhost:8080"
echo ""
echo "Press Ctrl+C to stop all services"

# Wait for interrupt
trap "echo 'Stopping services...'; kill $CORE_PID $INGESTION_PID $OCR_PID $TRANSLATION_PID $LAYOUT_PID $REVIEW_PID $UI_PID 2>/dev/null; exit" INT
wait
