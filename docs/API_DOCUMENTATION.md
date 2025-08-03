# 📚 MCP Arabic Translation System - API Documentation

## 🎯 System Overview

The MCP Arabic Translation System is a **Phase One** complete foundation for scholarly Arabic-to-English translation. All core services are operational with standardized MCP context packet exchange.

## 🏗️ Architecture

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   UI Dashboard  │    │    MCP Core     │    │  Context Store  │
│   Port: 3000    │◄──►│   Port: 8000    │◄──►│  PostgreSQL     │
└─────────────────┘    └─────────────────┘    └─────────────────┘
                                │
         ┌──────────────────────┼──────────────────────┐
         ▼                      ▼                      ▼
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│  Ingestion      │    │      OCR        │    │  Translation    │
│  Port: 8001     │    │   Port: 8002    │    │   Port: 8004    │
└─────────────────┘    └─────────────────┘    └─────────────────┘
                                │
                                ▼
                       ┌─────────────────┐
                       │     Layout      │
                       │   Port: 8005    │
                       └─────────────────┘
```

## 🔗 Service Endpoints

### **MCP Core (Port 8000)**
Central routing and context management

- `GET /` - System overview
- `GET /health` - Health check
- `GET /stats` - System statistics
- `POST /context` - Create new context
- `GET /context/{id}` - Get context by ID
- `PUT /context/{id}` - Update context
- `POST /route/{id}` - Route context to service
- `GET /contexts` - List all contexts

### **Ingestion Service (Port 8001)**
File upload and analysis

- `GET /` - Service overview
- `GET /health` - Health check
- `POST /upload` - Upload file (PDF, DOCX, EPUB, Images)
- `GET /files` - List processed files
- `GET /files/{id}` - Get file info
- `GET /stats` - Processing statistics

### **OCR Service (Port 8002)**
Arabic text extraction

- `GET /` - Service overview  
- `GET /health` - Health check
- `POST /process` - Process MCP context
- `POST /process-image` - Direct image OCR
- `GET /results/{id}` - Get OCR result
- `GET /stats` - OCR statistics

### **Translation Service (Port 8004)**
Arabic-to-English translation with Islamic glossary

- `GET /` - Service overview
- `GET /health` - Health check  
- `POST /process` - Process MCP context
- `POST /translate` - Direct translation
- `GET /glossary` - Islamic terminology glossary
- `GET /stats` - Translation statistics

### **Layout Service (Port 8005)**
Document formatting and generation

- `GET /` - Service overview
- `GET /health` - Health check
- `POST /process` - Process MCP context
- `GET /results/{id}` - Get formatted document
- `GET /stats` - Layout statistics

## 📦 MCP Context Packet Schema

```json
{
  "id": "uuid4-string",
  "service": "ingestion|ocr|translation|layout|review",
  "status": "pending|processing|completed|failed|cancelled",
  "data": {
    "file_info": {...},
    "ocr_result": {...},
    "translation_result": {...},
    "layout_result": {...}
  },
  "timestamp": "2025-08-03T12:00:00.000000",
  "metadata": {...},
  "parent_context": "optional-parent-id",
  "children": ["child-id-1", "child-id-2"]
}
```

## 🔄 Processing Pipeline

1. **Upload** → Ingestion Service analyzes file
2. **Route** → MCP Core creates context and routes to appropriate service
3. **OCR** → Extract text from scanned documents  
4. **Translation** → Scholarly Arabic-to-English translation
5. **Layout** → Format into structured document
6. **Review** → Human-in-the-loop validation (Phase 2)

## 🛡️ Authentication

Services use token-based authentication:

```bash
# Service tokens for inter-service communication
ingestion: "mcp-ingestion-secure-token"
ocr: "mcp-ocr-secure-token"  
translation: "mcp-translation-secure-token"
layout: "mcp-layout-secure-token"
```

## 📊 Current Status

✅ **Completed (Phase One)**:
- [x] MCP Core routing system
- [x] Standardized context packet schemas  
- [x] Ingestion service (PDF, DOCX, EPUB, Images)
- [x] OCR service with Arabic support
- [x] Translation service with Islamic glossary
- [x] Layout service skeleton
- [x] Authentication system
- [x] PostgreSQL context storage
- [x] End-to-end pipeline testing

⏳ **Next Phase**:
- [ ] RabbitMQ + Celery job queue
- [ ] S3/MinIO file storage
- [ ] Enhanced UI dashboard
- [ ] Docker containerization
- [ ] Comprehensive testing

## 🚀 Getting Started

1. **Start all services**:
```bash
# MCP Core
python -m uvicorn mcp_core.main:app --host 0.0.0.0 --port 8000 &

# Services  
python -m uvicorn services.ingestion.main:app --host 0.0.0.0 --port 8001 &
python -m uvicorn services.ocr.main:app --host 0.0.0.0 --port 8002 &
python -m uvicorn services.translate.main:app --host 0.0.0.0 --port 8004 &
python -m uvicorn services.layout.main:app --host 0.0.0.0 --port 8005 &

# UI Dashboard
python -m uvicorn ui.main:app --host 0.0.0.0 --port 3000 &
```

2. **Upload a document**:
```bash
curl -X POST http://localhost:8001/upload \
  -F "file=@document.pdf"
```

3. **Monitor progress**:
```bash
curl http://localhost:8000/stats
```

## 📝 Example Usage

```python
import httpx

# Upload document
with open("arabic_document.pdf", "rb") as f:
    response = httpx.post("http://localhost:8001/upload", 
                         files={"file": f})

file_info = response.json()
print(f"Processed: {file_info['file_info']['file_id']}")

# Check processing status
stats = httpx.get("http://localhost:8000/stats").json()
print(f"Pipeline status: {stats['service_stats']}")
```

---

**Phase One Complete ✅** - MCP foundation ready for scholarly Arabic translation workflow.