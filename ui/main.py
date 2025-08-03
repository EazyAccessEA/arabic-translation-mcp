"""
UI Dashboard - Web interface for MCP Arabic Translation System
"""

from fastapi import FastAPI, UploadFile, File, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
import httpx
import logging
from datetime import datetime
import uvicorn
from typing import Dict, Any

from mcp_core.logging_config import setup_logging

# Setup logging
logger = setup_logging("ui_dashboard")

app = FastAPI(
    title="MCP UI Dashboard",
    version="2.0.0",
    description="Web interface for Arabic translation system",
    docs_url="/docs",
    redoc_url="/redoc"
)

# Mount static files and templates
app.mount("/static", StaticFiles(directory="ui/static"), name="static")
templates = Jinja2Templates(directory="ui/templates")

# Service endpoints
SERVICES = {
    "mcp_core": "http://localhost:8000",
    "ingestion": "http://localhost:8001",
    "ocr": "http://localhost:8002",
    "translation": "http://localhost:8004",
    "layout": "http://localhost:8005",
    "review": "http://localhost:8006"
}

class TranslationRequest(BaseModel):
    text: str
    preserve_glossary: bool = True

@app.get("/", response_class=HTMLResponse)
async def dashboard(request: Request):
    """Main dashboard page"""
    return templates.TemplateResponse("dashboard.html", {"request": request})

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "dashboard",
        "timestamp": datetime.now().isoformat()
    }

@app.post("/upload-file")
async def upload_file(file: UploadFile = File(...)):
    """Upload file through the dashboard"""
    try:
        logger.info(f"Dashboard: Uploading {file.filename} ({file.content_type})")
        
        # Read file content once
        file_content = await file.read()
        logger.info(f"File content read: {len(file_content)} bytes")
        
        # Send to ingestion service
        files = {"file": (file.filename, file_content, file.content_type)}
        logger.info(f"Sending to ingestion service: {SERVICES['ingestion']}/upload")
        response = httpx.post(f"{SERVICES['ingestion']}/upload", files=files, timeout=30)
        
        logger.info(f"Ingestion service response: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            logger.info(f"Upload successful: {result}")
            return {
                "success": True,
                "message": f"File {file.filename} processed successfully!",
                "file_info": result.get("file_info", {}),
                "next_step": "Check if it needs OCR processing"
            }
        else:
            error_msg = f"Upload failed: {response.status_code} - {response.text}"
            logger.error(error_msg)
            return {
                "success": False,
                "error": error_msg
            }
            
    except Exception as e:
        logger.error(f"Upload error: {str(e)}")
        return {
            "success": False,
            "error": str(e)
        }

@app.post("/process-image")
async def process_image(file: UploadFile = File(...)):
    """Process image for OCR"""
    try:
        logger.info(f"Dashboard: Processing image {file.filename}")
        
        # Read file content once
        file_content = await file.read()
        
        # Send to OCR service with longer timeout for image processing
        files = {"file": (file.filename, file_content, file.content_type)}
        response = httpx.post(f"{SERVICES['ocr']}/process-image", files=files, timeout=120)
        
        if response.status_code == 200:
            result = response.json()
            return {
                "success": True,
                "message": "Image processed successfully!",
                "ocr_result": result.get("result", {}),
                "preview": result.get("preview", "")
            }
        else:
            return {
                "success": False,
                "error": f"OCR processing failed: {response.status_code}"
            }
            
    except Exception as e:
        logger.error(f"Image processing error: {str(e)}")
        return {
            "success": False,
            "error": str(e)
        }

@app.post("/translate-text")
async def translate_text(request: TranslationRequest):
    """Translate text through the dashboard"""
    try:
        logger.info(f"Dashboard: Translating text ({len(request.text)} chars)")
        
        # Send to translation service
        response = httpx.post(
            f"{SERVICES['translation']}/translate",
            json=request.model_dump(),
            timeout=30
        )
        
        if response.status_code == 200:
            result = response.json()
            return {
                "success": True,
                "message": "Translation completed!",
                "translation": result.get("result", {}),
                "translation_id": result.get("translation_id", "")
            }
        else:
            return {
                "success": False,
                "error": f"Translation failed: {response.status_code}"
            }
            
    except Exception as e:
        logger.error(f"Translation error: {str(e)}")
        return {
            "success": False,
            "error": str(e)
        }

@app.get("/services/status")
async def get_services_status():
    """Get status of all services"""
    status = {}
    
    for service_name, service_url in SERVICES.items():
        try:
            response = httpx.get(f"{service_url}/health", timeout=5)
            status[service_name] = {
                "status": "healthy" if response.status_code == 200 else "unhealthy",
                "response_time": response.elapsed.total_seconds()
            }
        except Exception as e:
            status[service_name] = {
                "status": "unreachable",
                "error": str(e)
            }
    
    return {
        "services": status,
        "timestamp": datetime.now().isoformat()
    }

@app.get("/stats")
async def get_system_stats():
    """Get system-wide statistics"""
    stats = {}
    
    try:
        # Get MCP Core stats
        response = httpx.get(f"{SERVICES['mcp_core']}/stats", timeout=5)
        if response.status_code == 200:
            stats["mcp_core"] = response.json()
    except:
        stats["mcp_core"] = {"error": "unreachable"}
    
    try:
        # Get Ingestion stats
        response = httpx.get(f"{SERVICES['ingestion']}/stats", timeout=5)
        if response.status_code == 200:
            stats["ingestion"] = response.json()
    except:
        stats["ingestion"] = {"error": "unreachable"}
    
    try:
        # Get OCR stats
        response = httpx.get(f"{SERVICES['ocr']}/stats", timeout=5)
        if response.status_code == 200:
            stats["ocr"] = response.json()
    except:
        stats["ocr"] = {"error": "unreachable"}
    
    try:
        # Get Translation stats
        response = httpx.get(f"{SERVICES['translation']}/stats", timeout=5)
        if response.status_code == 200:
            stats["translation"] = response.json()
    except:
        stats["translation"] = {"error": "unreachable"}
    
    return {
        "system_stats": stats,
        "timestamp": datetime.now().isoformat()
    }

@app.get("/debug")
async def debug_page():
    """Simple debug page to test basic functionality"""
    with open("/Users/abuaa/Desktop/arabic-translation-mcp/debug.html", "r") as f:
        return HTMLResponse(f.read())

if __name__ == "__main__":
    logger.info("Starting MCP UI Dashboard...")
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8080,
        log_level="info",
        access_log=True
    ) 