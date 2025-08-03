"""
DOCX Processor - Handles Word document analysis and text extraction
"""

import io
import uuid
import logging
from typing import Dict, Any
import docx

from ..models import FileInfo

logger = logging.getLogger(__name__)


class DOCXProcessor:
    """Handles DOCX file processing and analysis"""
    
    @staticmethod
    def analyze_docx(file_content: bytes, filename: str) -> FileInfo:
        """Analyze a Word document and extract information"""
        try:
            doc_file = io.BytesIO(file_content)
            doc = docx.Document(doc_file)
            
            # Count paragraphs as rough page estimate
            paragraphs = [p for p in doc.paragraphs if p.text.strip()]
            paragraph_count = len(paragraphs)
            estimated_pages = max(1, paragraph_count // 10)  # Rough estimate
            
            # Word docs are usually not scanned
            is_scanned = False
            
            # Extract text content
            extracted_text = ""
            for i, para in enumerate(paragraphs[:50]):  # Limit to first 50 paragraphs
                extracted_text += f"\n{para.text}"
            
            file_id = str(uuid.uuid4())
            
            return FileInfo(
                file_id=file_id,
                original_name=filename,
                file_type="DOCX",
                page_count=estimated_pages,
                is_scanned=is_scanned,
                file_size=len(file_content),
                status="analyzed",
                extracted_text=extracted_text[:10000] if extracted_text else None,  # Limit text size
                metadata={
                    "paragraphs": paragraph_count,
                    "sections": len(doc.sections),
                    "tables": len(doc.tables)
                }
            )
        except Exception as e:
            logger.error(f"Error analyzing DOCX {filename}: {str(e)}")
            raise ValueError(f"Could not analyze DOCX: {str(e)}")
    
    @staticmethod
    def validate_docx(file_content: bytes) -> bool:
        """Validate DOCX file content"""
        try:
            doc_file = io.BytesIO(file_content)
            docx.Document(doc_file)
            return True
        except Exception:
            return False 