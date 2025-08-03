"""
Image Processor - Handles image file analysis and metadata extraction
"""

import io
import uuid
import logging
from typing import Dict, Any
from PIL import Image

from ..models import FileInfo

logger = logging.getLogger(__name__)


class ImageProcessor:
    """Handles image file processing and analysis"""
    
    @staticmethod
    def analyze_image(file_content: bytes, filename: str) -> FileInfo:
        """Analyze an image file and extract metadata"""
        try:
            image_file = io.BytesIO(file_content)
            image = Image.open(image_file)
            
            # Get image metadata
            width, height = image.size
            mode = image.mode
            format_name = image.format or "Unknown"
            
            # Images are typically scanned content
            is_scanned = True
            
            file_id = str(uuid.uuid4())
            
            return FileInfo(
                file_id=file_id,
                original_name=filename,
                file_type="IMAGE",
                page_count=1,  # Images are single page
                is_scanned=is_scanned,
                file_size=len(file_content),
                status="analyzed",
                extracted_text=None,  # Images don't have text content
                metadata={
                    "format": format_name.lower(),
                    "width": width,
                    "height": height,
                    "mode": mode,
                    "needs_ocr": True,
                    "content_type": "image"
                }
            )
        except Exception as e:
            logger.error(f"Error analyzing image {filename}: {str(e)}")
            raise ValueError(f"Could not analyze image: {str(e)}")
    
    @staticmethod
    def validate_image(file_content: bytes) -> bool:
        """Validate image file content"""
        try:
            image_file = io.BytesIO(file_content)
            Image.open(image_file)
            return True
        except Exception:
            return False
    
    @staticmethod
    def get_supported_formats() -> list:
        """Get list of supported image formats"""
        return ['jpg', 'jpeg', 'png', 'tiff', 'bmp', 'gif'] 