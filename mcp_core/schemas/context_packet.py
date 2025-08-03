"""
Shared Pydantic schemas for MCP context packets
"""

from pydantic import BaseModel, Field
from typing import Dict, Any, Optional, List
from datetime import datetime
from enum import Enum


class ServiceStatus(str, Enum):
    """Service status enumeration"""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ProcessingResult(BaseModel):
    """Result of a processing operation"""
    success: bool
    message: str
    data: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    processing_time: float
    timestamp: datetime = Field(default_factory=datetime.now)
    
    class Config:
        json_encoders = {datetime: lambda v: v.isoformat()}


# Standardized service-specific schemas
class FileInfo(BaseModel):
    """Standardized file information schema"""
    file_id: str
    original_name: str
    file_type: str
    page_count: int
    is_scanned: bool
    file_size: int
    status: str = "analyzed"
    extracted_text: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None
    created_at: datetime = Field(default_factory=datetime.now)
    
    class Config:
        json_encoders = {datetime: lambda v: v.isoformat()}


class TextBlock(BaseModel):
    """Text block from OCR"""
    text: str
    confidence: float
    x: int
    y: int
    width: int
    height: int
    language: Optional[str] = None


class OCRResult(BaseModel):
    """OCR processing result"""
    file_id: str
    original_filename: str
    page_number: int
    text_blocks: List[TextBlock]
    full_text: str
    cleaned_text: str
    language: str
    processing_time: float
    status: str = "completed"
    metadata: Optional[Dict[str, Any]] = None
    created_at: datetime = Field(default_factory=datetime.now)
    
    class Config:
        json_encoders = {datetime: lambda v: v.isoformat()}


class TranslationResult(BaseModel):
    """Translation processing result"""
    file_id: str
    original_text: str
    translated_text: str
    source_language: str = "ara"
    target_language: str = "eng"
    confidence_score: float
    glossary_terms_used: List[str] = Field(default_factory=list)
    processing_time: float
    status: str = "completed"
    metadata: Optional[Dict[str, Any]] = None
    created_at: datetime = Field(default_factory=datetime.now)
    
    class Config:
        json_encoders = {datetime: lambda v: v.isoformat()}


class ContextPacket(BaseModel):
    """MCP Context Packet for inter-service communication"""
    id: str = Field(..., description="Unique context identifier")
    service: str = Field(..., description="Service name (ingestion, ocr, translation)")
    status: ServiceStatus = Field(default=ServiceStatus.PENDING, description="Current status")
    data: Dict[str, Any] = Field(default_factory=dict, description="Context data")
    timestamp: datetime = Field(default_factory=datetime.now, description="Creation timestamp")
    metadata: Optional[Dict[str, Any]] = Field(default=None, description="Additional metadata")
    parent_context: Optional[str] = Field(default=None, description="Parent context ID")
    children: List[str] = Field(default_factory=list, description="Child context IDs")
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        } 