"""
File Validators - Handles file validation and type checking
"""

import os
from fastapi import UploadFile, HTTPException
from typing import Set

# Supported file extensions
SUPPORTED_EXTENSIONS = {'.pdf', '.docx', '.epub', '.jpg', '.jpeg', '.png', '.tiff', '.bmp', '.gif'}

# Maximum file size (10MB)
MAX_FILE_SIZE = 10 * 1024 * 1024


class FileValidator:
    """Handles file validation and type checking"""
    
    @staticmethod
    def validate_file(file: UploadFile) -> None:
        """Validate uploaded file for type and size"""
        if not file.filename:
            raise HTTPException(status_code=400, detail="No filename provided")
        
        # Check file extension
        file_ext = os.path.splitext(file.filename.lower())[1]
        if file_ext not in SUPPORTED_EXTENSIONS:
            raise HTTPException(
                status_code=400, 
                detail=f"Unsupported file type. Supported: {', '.join(SUPPORTED_EXTENSIONS)}"
            )
        
        # Check file size (if available)
        if hasattr(file, 'size') and file.size and file.size > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=400, 
                detail=f"File too large. Maximum size: {MAX_FILE_SIZE // (1024*1024)}MB"
            )
    
    @staticmethod
    def get_supported_extensions() -> Set[str]:
        """Get set of supported file extensions"""
        return SUPPORTED_EXTENSIONS.copy()
    
    @staticmethod
    def get_max_file_size() -> int:
        """Get maximum allowed file size in bytes"""
        return MAX_FILE_SIZE
    
    @staticmethod
    def is_supported_extension(filename: str) -> bool:
        """Check if file extension is supported"""
        if not filename:
            return False
        file_ext = os.path.splitext(filename.lower())[1]
        return file_ext in SUPPORTED_EXTENSIONS 