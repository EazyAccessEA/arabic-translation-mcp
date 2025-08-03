"""
PDF Processor - Handles PDF file analysis and text extraction
"""

import io
import uuid
import logging
from typing import Dict, Any
import PyPDF2

from ..models import FileInfo

logger = logging.getLogger(__name__)


class PDFProcessor:
    """Handles PDF file processing and analysis"""
    
    @staticmethod
    def analyze_pdf(file_content: bytes, filename: str) -> FileInfo:
        """Analyze a PDF file and extract information"""
        try:
            pdf_file = io.BytesIO(file_content)
            pdf_reader = PyPDF2.PdfReader(pdf_file)
            
            page_count = len(pdf_reader.pages)
            
            # Check if it's scanned (no text) or text-based
            is_scanned = True
            extracted_text = ""
            
            # Analyze first 3 pages to determine if scanned
            for i, page in enumerate(pdf_reader.pages[:3]):
                text = page.extract_text().strip()
                extracted_text += f"\n--- Page {i+1} ---\n{text}"
                if len(text) > 50:  # If we find decent amount of text
                    is_scanned = False
            
            # Extract more text if not scanned
            if not is_scanned:
                for i, page in enumerate(pdf_reader.pages[3:10]):  # Get more pages
                    text = page.extract_text().strip()
                    extracted_text += f"\n--- Page {i+4} ---\n{text}"
            
            file_id = str(uuid.uuid4())
            
            return FileInfo(
                file_id=file_id,
                original_name=filename,
                file_type="PDF",
                page_count=page_count,
                is_scanned=is_scanned,
                file_size=len(file_content),
                status="analyzed",
                extracted_text=extracted_text[:10000] if extracted_text else None,  # Limit text size
                metadata={
                    "pdf_version": pdf_reader.metadata.get('/Producer', 'Unknown'),
                    "encrypted": pdf_reader.is_encrypted,
                    "pages_analyzed": min(10, page_count)
                }
            )
        except Exception as e:
            logger.error(f"Error analyzing PDF {filename}: {str(e)}")
            raise ValueError(f"Could not analyze PDF: {str(e)}")
    
    @staticmethod
    def validate_pdf(file_content: bytes) -> bool:
        """Validate PDF file content"""
        try:
            pdf_file = io.BytesIO(file_content)
            PyPDF2.PdfReader(pdf_file)
            return True
        except Exception:
            return False 