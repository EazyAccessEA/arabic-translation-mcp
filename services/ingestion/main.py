"""
Ingestion Service - Document processing for MCP Arabic Translation System
Clean, modular implementation following CLAUDE.md guidelines
"""

import os
import base64
import httpx
import logging
from datetime import datetime
from typing import Dict, Any

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from mcp_core.logging_config import setup_logging
from mcp_core.schemas.context_packet import ContextPacket, ProcessingResult

from .models import FileInfo, FileDatabase
from .validators import FileValidator
from .processors.pdf_processor import PDFProcessor
from .processors.docx_processor import DOCXProcessor
from .processors.image_processor import ImageProcessor

# Setup logging
logger = setup_logging("ingestion_service")

# Initialize FastAPI app
app = FastAPI(
    title="MCP Ingestion Service", 
    version="2.0.0",
    description="Service for processing PDF and Word documents",
    docs_url="/docs",
    redoc_url="/redoc"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize database
file_db = FileDatabase()


def analyze_file(file_content: bytes, filename: str) -> FileInfo:
    """Analyze file based on its type"""
    file_ext = os.path.splitext(filename.lower())[1]
    
    if file_ext == '.pdf':
        return PDFProcessor.analyze_pdf(file_content, filename)
    elif file_ext == '.docx':
        return DOCXProcessor.analyze_docx(file_content, filename)
    elif file_ext in ['.jpg', '.jpeg', '.png', '.tiff', '.bmp', '.gif']:
        return ImageProcessor.analyze_image(file_content, filename)
    else:
        raise ValueError(f"Unsupported file type: {file_ext}")


async def route_to_next_service(file_info: FileInfo, next_service: str, parent_context_id: str, file_content: str = None):
    """Route processed file to the next service in the pipeline"""
    try:
        # Prepare context data
        context_data = {
            "parent_context_id": parent_context_id,
            "file_info": file_info.dict(),
            "source_service": "ingestion",
            "target_service": next_service,
            "timestamp": datetime.now().isoformat()
        }
        
        # Add file content if provided
        if file_content:
            context_data["file_content"] = base64.b64encode(file_content.encode()).decode()
            logger.info(f"Added file content ({len(file_content)} chars) for {next_service} service")
        
        # Create context packet
        context_packet = ContextPacket(
            context_id=str(parent_context_id),
            source_service="ingestion",
            target_service=next_service,
            data=context_data,
            timestamp=datetime.now()
        )
        
        logger.info(f"Prepared context data for {next_service}: {len(context_data)} keys")
        
        # Send to MCP Core for routing
        async with httpx.AsyncClient() as client:
            response = await client.post(
                "http://localhost:8000/route",
                json=context_packet.dict(),
                timeout=30.0
            )
            
            if response.status_code == 200:
                logger.info(f"Successfully routed to {next_service} service")
                return True
            else:
                logger.error(f"Failed to route to {next_service}: {response.status_code}")
                return False
                
    except Exception as e:
        logger.error(f"Error routing to {next_service}: {str(e)}")
        return False


async def notify_mcp_core(file_info: FileInfo):
    """Notify MCP Core about new file processing"""
    try:
        context_packet = ContextPacket(
            context_id=file_info.file_id,
            source_service="ingestion",
            target_service="mcp_core",
            data={
                "file_info": file_info.dict(),
                "event_type": "file_processed",
                "timestamp": datetime.now().isoformat()
            },
            timestamp=datetime.now()
        )
        
        async with httpx.AsyncClient() as client:
            response = await client.post(
                "http://localhost:8000/context",
                json=context_packet.dict(),
                timeout=30.0
            )
            
            if response.status_code == 200:
                logger.info(f"Notified MCP Core about file {file_info.file_id}")
                return True
            else:
                logger.error(f"Failed to notify MCP Core: {response.status_code}")
                return False
                
    except Exception as e:
        logger.error(f"Error notifying MCP Core: {str(e)}")
        return False


# API Endpoints
@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "service": "MCP Ingestion Service",
        "version": "2.0.0",
        "description": "Document processing and analysis",
        "status": "healthy",
        "supported_formats": list(FileValidator.get_supported_extensions())
    }


@app.post("/upload")
async def upload_file(file: UploadFile = File(...)):
    """Upload and process a file"""
    try:
        # Validate file
        FileValidator.validate_file(file)
        
        # Read file content
        file_content = await file.read()
        logger.info(f"Received file: {file.filename} ({len(file_content)} bytes)")
        
        # Analyze file
        file_info = analyze_file(file_content, file.filename)
        logger.info(f"Analyzed {file_info.file_type} file: {file.filename} ({file_info.page_count} pages, {len(file_content)} bytes)")
        
        # Add to database
        file_db.add_file(file_info)
        
        # Notify MCP Core
        await notify_mcp_core(file_info)
        
        # Route to next service based on file type
        if file_info.is_scanned:
            logger.info("File is scanned, routing to OCR service")
            await route_to_next_service(file_info, "ocr", file_info.file_id, file_info.extracted_text)
        else:
            logger.info("File has text content, routing to translation service")
            await route_to_next_service(file_info, "translation", file_info.file_id, file_info.extracted_text)
        
        logger.info(f"Successfully processed {file.filename} - ID: {file_info.file_id}")
        
        return {
            "success": True,
            "file_info": file_info.dict(),
            "message": f"File {file.filename} processed successfully!"
        }
        
    except Exception as e:
        logger.error(f"Upload error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/process")
async def process_context(context: ContextPacket):
    """Process context from other services"""
    try:
        # Extract file info from context
        file_info_data = context.data.get("file_info")
        if not file_info_data:
            raise ValueError("No file_info in context data")
        
        file_info = FileInfo(**file_info_data)
        
        # Process based on context
        logger.info(f"Processing context for file: {file_info.original_name}")
        
        # Add to database
        file_db.add_file(file_info)
        
        return ProcessingResult(
            success=True,
            message=f"Context processed for {file_info.original_name}",
            data={"file_id": file_info.file_id}
        )
        
    except Exception as e:
        logger.error(f"Context processing error: {str(e)}")
        return ProcessingResult(
            success=False,
            message=f"Context processing failed: {str(e)}"
        )


@app.get("/files")
async def list_files():
    """List all processed files"""
    files = file_db.get_all_files()
    return {
        "total_files": len(files),
        "files": [file_info.dict() for file_info in files.values()]
    }


@app.get("/files/{file_id}")
async def get_file_info(file_id: str):
    """Get specific file information"""
    file_info = file_db.get_file(file_id)
    if not file_info:
        raise HTTPException(status_code=404, detail="File not found")
    return file_info.dict()


@app.get("/stats")
async def get_stats():
    """Get service statistics"""
    return file_db.get_stats()


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "ingestion",
        "timestamp": datetime.now().isoformat(),
        "processed_files": file_db.stats["total_files"]
    }


if __name__ == "__main__":
    import uvicorn
    logger.info("🚀 Starting Ingestion Service...")
    uvicorn.run(app, host="0.0.0.0", port=8001) 