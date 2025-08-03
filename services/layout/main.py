#!/usr/bin/env python3
"""
Layout Service - Output builder MCP agent
Converts MCP translation objects into structured book templates
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import json
import httpx
from datetime import datetime
from typing import Dict, List, Optional, Any
from mcp_core.logging_config import setup_logging
from mcp_core.schemas.context_packet import ContextPacket, ProcessingResult

logger = setup_logging("layout_service")

app = FastAPI(
    title="MCP Layout Service",
    description="Output builder MCP agent for structured document generation",
    version="2.0.0"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Models
class LayoutRequest(BaseModel):
    context_id: str = Field(..., description="MCP context identifier")
    translation_data: Dict[str, Any] = Field(..., description="Translation content")
    output_format: str = Field(default="pdf", description="Output format (pdf, docx, epub)")
    template_type: str = Field(default="scholarly", description="Template type")

class LayoutResult(BaseModel):
    context_id: str
    output_url: str
    format: str
    page_count: int
    processing_time: float
    timestamp: datetime

# In-memory storage for layout results
layout_database: Dict[str, LayoutResult] = {}

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "layout",
        "timestamp": datetime.now(),
        "processed_layouts": len(layout_database)
    }

@app.get("/stats")
async def get_stats():
    """Get service statistics"""
    return {
        "total_layouts": len(layout_database),
        "formats_processed": list(set(result.format for result in layout_database.values())),
        "last_processed": max([result.timestamp for result in layout_database.values()]) if layout_database else None
    }

@app.post("/layout", response_model=LayoutResult)
async def create_layout(request: LayoutRequest):
    """Create structured layout from translation data"""
    try:
        logger.info(f"Processing layout for context {request.context_id}")
        
        # Simulate layout processing
        import time
        start_time = time.time()
        
        # Mock layout generation
        layout_result = LayoutResult(
            context_id=request.context_id,
            output_url=f"/outputs/{request.context_id}.{request.output_format}",
            format=request.output_format,
            page_count=len(request.translation_data.get("pages", [])),
            processing_time=time.time() - start_time,
            timestamp=datetime.now()
        )
        
        layout_database[request.context_id] = layout_result
        
        # Notify MCP Core
        await notify_mcp_core(request.context_id, "layout", "completed")
        
        logger.info(f"Layout completed for context {request.context_id}")
        return layout_result
        
    except Exception as e:
        logger.error(f"Layout processing failed: {str(e)}")
        await notify_mcp_core(request.context_id, "layout", "failed")
        raise HTTPException(status_code=500, detail=f"Layout processing failed: {str(e)}")

@app.get("/layout/{context_id}", response_model=LayoutResult)
async def get_layout(context_id: str):
    """Get layout result by context ID"""
    if context_id not in layout_database:
        raise HTTPException(status_code=404, detail="Layout not found")
    return layout_database[context_id]

@app.post("/process")
async def process_context(context_packet: ContextPacket):
    """Process MCP context packet"""
    try:
        logger.info(f"Processing context {context_packet.id} for layout service")
        
        # Extract translation data from context
        translation_data = context_packet.data.get("translation", {})
        
        if not translation_data:
            raise HTTPException(status_code=400, detail="No translation data in context")
        
        # Create layout request
        layout_request = LayoutRequest(
            context_id=context_packet.id,
            translation_data=translation_data,
            output_format=context_packet.data.get("output_format", "pdf"),
            template_type=context_packet.data.get("template_type", "scholarly")
        )
        
        # Process layout
        layout_result = await create_layout(layout_request)
        
        # Update context with layout result
        context_packet.data["layout"] = {
            "output_url": layout_result.output_url,
            "format": layout_result.format,
            "page_count": layout_result.page_count
        }
        
        return ProcessingResult(
            context_id=context_packet.id,
            service="layout",
            status="completed",
            data=context_packet.data,
            timestamp=datetime.now()
        )
        
    except Exception as e:
        logger.error(f"Context processing failed: {str(e)}")
        return ProcessingResult(
            context_id=context_packet.id,
            service="layout",
            status="failed",
            error=str(e),
            timestamp=datetime.now()
        )

async def notify_mcp_core(context_id: str, service: str, status: str):
    """Notify MCP Core of service status"""
    try:
        async with httpx.AsyncClient() as client:
            await client.post(
                "http://localhost:8000/context/update",
                json={
                    "context_id": context_id,
                    "service": service,
                    "status": status,
                    "timestamp": datetime.now().isoformat()
                }
            )
    except Exception as e:
        logger.error(f"Failed to notify MCP Core: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    logger.info("🚀 Starting MCP Layout Service...")
    uvicorn.run(app, host="0.0.0.0", port=8005, log_level="info", access_log=True) 