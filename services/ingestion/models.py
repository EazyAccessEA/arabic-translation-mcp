"""
Ingestion Service Models - Data models for document processing
"""

from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional, Dict, Any


class FileInfo(BaseModel):
    """Enhanced file information model for document processing"""
    file_id: str = Field(..., description="Unique file identifier")
    original_name: str = Field(..., description="Original filename")
    file_type: str = Field(..., description="File type (PDF, DOCX, EPUB, IMAGE)")
    page_count: int = Field(..., description="Number of pages")
    is_scanned: bool = Field(..., description="Whether file contains scanned content")
    file_size: int = Field(..., description="File size in bytes")
    status: str = Field(default="analyzed", description="Processing status")
    extracted_text: Optional[str] = Field(default=None, description="Extracted text content")
    metadata: Optional[Dict[str, Any]] = Field(default=None, description="Additional metadata")
    created_at: datetime = Field(default_factory=datetime.now, description="Processing timestamp")
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class FileDatabase:
    """In-memory file database with statistics tracking"""
    
    def __init__(self):
        self.files: Dict[str, FileInfo] = {}
        self.stats = {
            "total_files": 0,
            "pdf_files": 0,
            "docx_files": 0,
            "epub_files": 0,
            "image_files": 0,
            "scanned_files": 0
        }
    
    def add_file(self, file_info: FileInfo) -> None:
        """Add file to database and update statistics"""
        self.files[file_info.file_id] = file_info
        self.stats["total_files"] += 1
        
        # Update file type statistics
        if file_info.file_type == "PDF":
            self.stats["pdf_files"] += 1
        elif file_info.file_type == "DOCX":
            self.stats["docx_files"] += 1
        elif file_info.file_type == "EPUB":
            self.stats["epub_files"] += 1
        elif file_info.file_type == "IMAGE":
            self.stats["image_files"] += 1
            
        # Update scanned file statistics
        if file_info.is_scanned:
            self.stats["scanned_files"] += 1
    
    def get_file(self, file_id: str) -> Optional[FileInfo]:
        """Get file by ID"""
        return self.files.get(file_id)
    
    def get_all_files(self) -> Dict[str, FileInfo]:
        """Get all files"""
        return self.files.copy()
    
    def get_stats(self) -> Dict[str, Any]:
        """Get database statistics"""
        return self.stats.copy()
    
    def clear(self) -> None:
        """Clear all files and reset statistics"""
        self.files.clear()
        self.stats = {
            "total_files": 0,
            "pdf_files": 0,
            "docx_files": 0,
            "epub_files": 0,
            "image_files": 0,
            "scanned_files": 0
        } 