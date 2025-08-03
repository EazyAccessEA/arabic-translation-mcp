#!/bin/bash

# MCP Arabic Translation System - Bootstrap Script
# One-shot development startup script

set -e

echo "🚀 MCP Arabic Translation System - Bootstrap Script"
echo "=================================================="

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Function to print colored output
print_status() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

print_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Check if we're in the right directory
if [ ! -f "requirements.txt" ]; then
    print_error "Please run this script from the project root directory"
    exit 1
fi

print_status "Setting up MCP Arabic Translation System..."

# Check Python version
PYTHON_VERSION=$(python3 --version 2>&1 | awk '{print $2}' | cut -d. -f1,2)
REQUIRED_VERSION="3.12"

if [ "$(printf '%s\n' "$REQUIRED_VERSION" "$PYTHON_VERSION" | sort -V | head -n1)" != "$REQUIRED_VERSION" ]; then
    print_error "Python 3.12+ is required. Found: $PYTHON_VERSION"
    exit 1
fi

print_success "Python version: $PYTHON_VERSION"

# Create virtual environment if it doesn't exist
if [ ! -d "venv" ]; then
    print_status "Creating virtual environment..."
    python3 -m venv venv
    print_success "Virtual environment created"
else
    print_status "Virtual environment already exists"
fi

# Activate virtual environment
print_status "Activating virtual environment..."
source venv/bin/activate

# Upgrade pip
print_status "Upgrading pip..."
pip install --upgrade pip

# Install dependencies
print_status "Installing Python dependencies..."
pip install -r requirements.txt
print_success "Dependencies installed"

# Check system dependencies
print_status "Checking system dependencies..."

# Check Tesseract
if command -v tesseract &> /dev/null; then
    TESSERACT_VERSION=$(tesseract --version | head -1)
    print_success "Tesseract found: $TESSERACT_VERSION"
else
    print_warning "Tesseract not found. Install with: brew install tesseract tesseract-lang"
fi

# Check Poppler
if command -v pdftoppm &> /dev/null; then
    POPPLER_VERSION=$(pdftoppm -v | head -1)
    print_success "Poppler found: $POPPLER_VERSION"
else
    print_warning "Poppler not found. Install with: brew install poppler"
fi

# Create necessary directories
print_status "Creating project directories..."
mkdir -p logs
mkdir -p tests
mkdir -p docker
print_success "Directories created"

# Set up environment variables
print_status "Setting up environment variables..."
cat > .env << EOF
# MCP Arabic Translation System Environment Variables
MCP_CORE_PORT=8000
INGESTION_SERVICE_PORT=8001
OCR_SERVICE_PORT=8002
TRANSLATION_SERVICE_PORT=8004
UI_DASHBOARD_PORT=8080

# Logging
LOG_LEVEL=INFO
LOG_FORMAT=%(asctime)s - %(name)s - %(levelname)s - %(message)s

# Security (change in production)
JWT_SECRET_KEY=mcp-secret-key-change-in-production
EOF

print_success "Environment file created"

# Create startup script
print_status "Creating startup script..."
cat > start_services.sh << 'EOF'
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

# Start UI Dashboard
echo "Starting UI Dashboard on port 8080..."
python -m ui.main &
UI_PID=$!
sleep 5

echo "All services started!"
echo "PIDs: Core=$CORE_PID, Ingestion=$INGESTION_PID, OCR=$OCR_PID, Translation=$TRANSLATION_PID, UI=$UI_PID"

# Test services
echo "Testing services..."
sleep 2
curl -s http://localhost:8000/health >/dev/null && echo " ✅ MCP Core" || echo " ❌ MCP Core"
curl -s http://localhost:8001/health >/dev/null && echo " ✅ Ingestion" || echo " ❌ Ingestion"
curl -s http://localhost:8002/health >/dev/null && echo " ✅ OCR" || echo " ❌ OCR"
curl -s http://localhost:8004/health >/dev/null && echo " ✅ Translation" || echo " ❌ Translation"
curl -s http://localhost:8080/health >/dev/null && echo " ✅ UI Dashboard" || echo " ❌ UI Dashboard"

echo ""
echo "Services are running on:"
echo "  MCP Core: http://localhost:8000"
echo "  Ingestion: http://localhost:8001"
echo "  OCR: http://localhost:8002"
echo "  Translation: http://localhost:8004"
echo "  UI Dashboard: http://localhost:8080"
echo ""
echo "Press Ctrl+C to stop all services"

# Wait for interrupt
trap "echo 'Stopping services...'; kill $CORE_PID $INGESTION_PID $OCR_PID $TRANSLATION_PID $UI_PID 2>/dev/null; exit" INT
wait
EOF

chmod +x start_services.sh
print_success "Startup script created"

# Create Docker Compose file
print_status "Creating Docker Compose configuration..."
cat > docker/docker-compose.yml << 'EOF'
version: '3.8'

services:
  mcp-core:
    build:
      context: ..
      dockerfile: docker/Dockerfile-core
    ports:
      - "8000:8000"
    environment:
      - LOG_LEVEL=INFO
    volumes:
      - ../logs:/app/logs
    networks:
      - mcp-network

  ingestion:
    build:
      context: ..
      dockerfile: docker/Dockerfile-ingestion
    ports:
      - "8001:8001"
    environment:
      - LOG_LEVEL=INFO
    volumes:
      - ../logs:/app/logs
    networks:
      - mcp-network

  ocr:
    build:
      context: ..
      dockerfile: docker/Dockerfile-ocr
    ports:
      - "8002:8002"
    environment:
      - LOG_LEVEL=INFO
    volumes:
      - ../logs:/app/logs
    networks:
      - mcp-network

  translation:
    build:
      context: ..
      dockerfile: docker/Dockerfile-translation
    ports:
      - "8004:8004"
    environment:
      - LOG_LEVEL=INFO
    volumes:
      - ../logs:/app/logs
    networks:
      - mcp-network

  ui:
    build:
      context: ..
      dockerfile: docker/Dockerfile-ui
    ports:
      - "8080:8080"
    environment:
      - LOG_LEVEL=INFO
    volumes:
      - ../logs:/app/logs
    networks:
      - mcp-network

networks:
  mcp-network:
    driver: bridge
EOF

print_success "Docker Compose configuration created"

# Create README
print_status "Creating README..."
cat > README.md << 'EOF'
# MCP Arabic Translation System

A comprehensive Arabic-to-English translation system with OCR capabilities, designed for processing Islamic texts with theological accuracy.

## 🏗️ Architecture

The system consists of multiple microservices:

- **MCP Core** (`mcp_core/`) - Central command system (Port 8000)
- **Ingestion Service** (`services/ingestion/`) - Document processing (Port 8001)
- **OCR Service** (`services/ocr/`) - Text extraction from images (Port 8002)
- **Translation Service** (`services/translate/`) - Arabic-English translation (Port 8004)
- **UI Dashboard** (`ui/`) - Web interface (Port 8080)

## 🚀 Quick Start

### Prerequisites

- Python 3.12+
- Tesseract OCR with Arabic language support
- Poppler for PDF processing

### Installation

1. **Run the bootstrap script:**
   ```bash
   ./scripts/bootstrap.sh
   ```

2. **Start all services:**
   ```bash
   ./start_services.sh
   ```

3. **Access the dashboard:**
   - Open http://localhost:8080 in your browser

## 📁 Project Structure

```
mcp-project/
│
├── mcp_core/                     # MCP kernel (context router, logging, auth)
│   ├── __init__.py
│   ├── main.py                   # FastAPI app entrypoint for MCP kernel
│   ├── context_router.py         # Handles routing between nodes
│   ├── auth.py                   # Placeholder for API keys/jwt later
│   ├── logging_config.py
│   └── schemas/                  # Shared Pydantic schemas
│       ├── __init__.py
│       └── context_packet.py
│
├── services/
│   ├── ingestion/                # Ingestion Node (PDF/DOCX/EPUB/TIFF/JPEG)
│   │   ├── __init__.py
│   │   ├── main.py
│   │   └── handlers.py
│   │
│   ├── ocr/                      # OCR Node
│   │   ├── __init__.py
│   │   ├── main.py
│   │   └── ocr_engine.py
│
├── ui/                           # React dashboard (Phase 4)
│
├── docker/
│   ├── docker-compose.yml        # Multi-service environment
│   ├── Dockerfile-core           # MCP kernel image
│   ├── Dockerfile-ingestion      # Ingestion Node image
│   ├── Dockerfile-ocr            # OCR Node image
│
├── tests/                        # Unit/integration tests
│
├── scripts/
│   └── bootstrap.sh              # One-shot dev startup script
│
├── requirements.txt              # Python deps (FastAPI, Pydantic, Celery, etc.)
└── README.md
```

## 🔧 Services

### MCP Core (Port 8000)
- Central coordination system
- Manages contexts and service communication
- API: http://localhost:8000/docs

### Ingestion Service (Port 8001)
- Processes PDF and Word documents
- Analyzes document structure and content
- API: http://localhost:8001/docs

### OCR Service (Port 8002)
- Extracts Arabic and English text from images
- Supports multiple image formats
- API: http://localhost:8002/docs

### Translation Service (Port 8004)
- Arabic-to-English translation with Islamic glossary
- Preserves theological terminology
- API: http://localhost:8004/docs

### UI Dashboard (Port 8080)
- Web interface for all operations
- File upload and processing
- Real-time status monitoring

## 📋 Features

- **Document Processing**: Upload and analyze PDF/DOCX files
- **OCR Processing**: Extract text from images and scanned documents
- **Arabic Translation**: Translate with Islamic terminology preservation
- **Centralized Management**: All services communicate through MCP Core
- **Web Dashboard**: User-friendly interface for all operations

## 🛠️ Development

### Starting Individual Services

```bash
# MCP Core
python -m mcp_core.main

# Ingestion Service
python -m services.ingestion.main

# OCR Service
python -m services.ocr.main

# Translation Service
python -m services.translate.main

# UI Dashboard
python -m ui.main
```

### Docker Deployment

```bash
cd docker
docker-compose up -d
```

## 🔍 API Endpoints

### Health Checks
- MCP Core: `GET http://localhost:8000/health`
- Ingestion: `GET http://localhost:8001/health`
- OCR: `GET http://localhost:8002/health`
- Translation: `GET http://localhost:8004/health`
- UI: `GET http://localhost:8080/health`

## 📚 Islamic Glossary

The translation service includes a comprehensive Islamic glossary with:
- Arabic terms and their proper English translations
- Theological terminology preservation
- Context-aware translations

## 🐛 Troubleshooting

### Common Issues

1. **Port conflicts**: Ensure no other services are using the required ports
2. **Tesseract not found**: Install Tesseract with Arabic language support
3. **File upload issues**: Check file size limits and supported formats

### Service Status

Check service health:
```bash
curl http://localhost:8000/health  # MCP Core
curl http://localhost:8001/health  # Ingestion
curl http://localhost:8002/health  # OCR
curl http://localhost:8004/health  # Translation
curl http://localhost:8080/health  # UI
```

## 📄 License

This project is designed for Arabic translation with Islamic text processing capabilities.
EOF

print_success "README created"

print_status "Bootstrap completed successfully!"
echo ""
print_success "🎉 MCP Arabic Translation System is ready!"
echo ""
echo "Next steps:"
echo "1. Run: ./start_services.sh"
echo "2. Open: http://localhost:8080"
echo "3. Check API docs: http://localhost:8000/docs"
echo ""
echo "Happy coding! 🚀" 