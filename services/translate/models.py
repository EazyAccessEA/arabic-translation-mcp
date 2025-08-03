"""
Translation Service Models - Data models for translation processing
"""

from pydantic import BaseModel, Field
from datetime import datetime
from typing import List, Optional, Dict, Any


class TranslationRequest(BaseModel):
    """Request model for translation"""
    text: str = Field(..., description="Arabic text to translate")
    preserve_glossary: bool = Field(default=True, description="Preserve Islamic terminology")
    context: Optional[str] = Field(default=None, description="Translation context")


class TranslationResult(BaseModel):
    """Result model for translation"""
    original_text: str
    translated_text: str
    glossary_terms_used: List[str] = Field(default_factory=list)
    confidence: float = Field(default=0.0, description="Translation confidence")
    processing_time: float
    timestamp: datetime = Field(default_factory=datetime.now)
    
    class Config:
        json_encoders = {datetime: lambda v: v.isoformat()}


class BatchTranslationRequest(BaseModel):
    """Request model for batch translation"""
    texts: List[str] = Field(..., description="List of Arabic texts to translate")
    preserve_glossary: bool = Field(default=True, description="Preserve Islamic terminology")
    context: Optional[str] = Field(default=None, description="Translation context")
    priority: int = Field(default=5, description="Processing priority (1=highest, 10=lowest)")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional metadata")


class BatchTranslationResult(BaseModel):
    """Result model for batch translation"""
    batch_id: str
    total_texts: int
    completed_texts: int
    failed_texts: int
    results: List[TranslationResult] = Field(default_factory=list)
    status: str = Field(default="processing", description="Batch status")
    created_at: datetime = Field(default_factory=datetime.now)
    completed_at: Optional[datetime] = Field(default=None)
    
    class Config:
        json_encoders = {datetime: lambda v: v.isoformat()}


class TranslationMemoryEntry(BaseModel):
    """Model for translation memory entries"""
    id: str
    source_text: str
    target_text: str
    confidence: float
    usage_count: int = Field(default=0)
    created_at: datetime = Field(default_factory=datetime.now)
    last_used: Optional[datetime] = Field(default=None)
    context: Optional[str] = Field(default=None)
    
    class Config:
        json_encoders = {datetime: lambda v: v.isoformat()} 