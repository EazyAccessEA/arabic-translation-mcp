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
