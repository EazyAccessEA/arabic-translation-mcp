"""
Enhanced OCR Service - Text extraction for MCP Arabic Translation System
"""

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import pytesseract
import cv2
import numpy as np
from PIL import Image
import io
import uuid
import httpx
from datetime import datetime
import logging
import base64
from typing import List, Dict, Optional, Any
from pdf2image import convert_from_path
import tempfile
import os
import uvicorn
import re

from mcp_core.logging_config import setup_logging
from mcp_core.schemas.context_packet import ContextPacket, ProcessingResult, TextBlock as StandardTextBlock, OCRResult as StandardOCRResult

# Setup logging
logger = setup_logging("ocr_service")

app = FastAPI(
    title="MCP OCR Service",
    version="2.0.0",
    description="Enhanced service for extracting Arabic and English text from images and PDFs",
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

# Data Models
class TextBlock(BaseModel):
    text: str
    confidence: float
    x: int
    y: int
    width: int
    height: int
    language: Optional[str] = None

class OCRResult(BaseModel):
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

# OCR Database with memory cap
class OCRDatabase:
    def __init__(self, max_entries: int = 1000):
        self.results: Dict[str, OCRResult] = {}
        self.stats = {
            "total_processed": 0,
            "images_processed": 0,
            "pdfs_processed": 0,
            "arabic_text_found": 0,
            "english_text_found": 0
        }
        self.max_entries = max_entries

    def add_result(self, result: OCRResult) -> None:
        """Add OCR result to database (with max_entries cap)"""
        if len(self.results) >= self.max_entries:
            oldest_key = next(iter(self.results))
            del self.results[oldest_key]
        self.results[result.file_id] = result
        self.stats["total_processed"] += 1
        if any(ord(char) > 127 for char in result.cleaned_text):
            self.stats["arabic_text_found"] += 1
        else:
            self.stats["english_text_found"] += 1

    def get_result(self, file_id: str) -> Optional[OCRResult]:
        return self.results.get(file_id)

    def get_all_results(self) -> Dict[str, OCRResult]:
        return self.results.copy()

    def get_stats(self) -> Dict[str, Any]:
        return self.stats.copy()

ocr_database = OCRDatabase()

SUPPORTED_IMAGE_TYPES = {'image/jpeg', 'image/png', 'image/bmp', 'image/tiff', 'image/webp'}
SUPPORTED_PDF_TYPES = {'application/pdf'}
MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB limit

@app.get("/")
async def root():
    stats = ocr_database.get_stats()
    return {
        "message": "Enhanced MCP OCR Service is running!",
        "processed_files": stats["total_processed"],
        "images_processed": stats["images_processed"],
        "pdfs_processed": stats["pdfs_processed"],
        "arabic_text_found": stats["arabic_text_found"],
        "english_text_found": stats["english_text_found"],
        "timestamp": datetime.now().isoformat()
    }

def validate_file(file: UploadFile) -> None:
    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided")
    if hasattr(file, 'size') and file.size and file.size > MAX_FILE_SIZE:
        raise HTTPException(status_code=400, detail=f"File too large. Maximum size: {MAX_FILE_SIZE // (1024*1024)}MB")

# Image Preprocessing
def enhanced_preprocess_image(image_array):
    try:
        gray = cv2.cvtColor(image_array, cv2.COLOR_RGB2GRAY) if len(image_array.shape) == 3 else image_array
        clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8,8))
        enhanced = clahe.apply(gray)
        denoised = cv2.fastNlMeansDenoising(enhanced, None, 10, 7, 21)
        adaptive_thresh = cv2.adaptiveThreshold(denoised, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2)
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (2, 1))
        processed = cv2.morphologyEx(adaptive_thresh, cv2.MORPH_CLOSE, kernel)
        logger.info("✅ Enhanced preprocessing completed")
        return processed
    except Exception as e:
        logger.warning(f"⚠️ Preprocessing failed, using fallback: {e}")
        return cv2.medianBlur(gray, 3)

# Text Cleaning
def clean_arabic_text(raw_text: str) -> str:
    if not raw_text:
        return ""
    
    # Remove OCR artifacts and noise
    cleaned = raw_text
    
    # Remove common OCR artifacts
    cleaned = re.sub(r'[^\u0600-\u06FF\u0020-\u007F\u00A0-\u00FF\d\.,;:!?()\-\[\]{}]', ' ', cleaned)
    
    # Fix common OCR errors
    ocr_fixes = {
        'ا اکت': 'اكت',
        'ران 00': 'ران',
        'لام اد': 'لام',
        'أل رشاع': 'الرشاع',
        'ممم کی': 'ممم',
        'ا ع 121': 'ا',
        'حك 72': 'حك',
        'امج : 0051': 'امج',
        'كات 2 : 53': 'كات',
        'لي ( . لبر': 'لي لبر',
        'طم , . م': 'طم م',
        'لحي, ب داس': 'لحي ب داس'
    }
    
    for error, fix in ocr_fixes.items():
        cleaned = cleaned.replace(error, fix)
    
    # Clean up whitespace and normalize
    cleaned = re.sub(r'\s+', ' ', cleaned.strip())
    
    # Remove isolated characters that are likely OCR errors
    words = cleaned.split()
    filtered_words = []
    for word in words:
        # Keep words with proper Arabic characters or meaningful content
        if len(word) > 1 or any('\u0600' <= c <= '\u06FF' for c in word) or word.isdigit():
            filtered_words.append(word)
    
    result = ' '.join(filtered_words)
    
    # Final cleanup
    result = re.sub(r'\s+', ' ', result.strip())
    
    return result

def detect_text_language(text: str) -> str:
    arabic_chars = len(re.findall(r'[\u0600-\u06FF]', text))
    english_chars = len(re.findall(r'[a-zA-Z]', text))
    total = arabic_chars + english_chars
    if total == 0: return "unknown"
    ratio = arabic_chars / total
    return "arabic" if ratio > 0.7 else "mixed" if ratio > 0.3 else "english"

# OCR Extraction
def extract_text_blocks(image_data, language='ara+eng'):
    import time
    start_time = time.time()
    image = Image.open(io.BytesIO(image_data))
    image_array = np.array(image)
    processed_image = enhanced_preprocess_image(image_array)

    # Whitelist config wrapped correctly
    custom_config = (
        "--oem 3 --psm 6 "
        "-c tessedit_char_whitelist='0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyzءآأؤإئابةتثجحخدذرزسشصضطظعغفقكلمنهوىيَُِّْ،؛؟ .,;:!?()-'"
    )

    ocr_data = pytesseract.image_to_data(processed_image, lang=language, config=custom_config, output_type=pytesseract.Output.DICT)

    text_blocks = []
    full_text_parts = []
    for i in range(len(ocr_data['text'])):
        text = ocr_data['text'][i].strip()
        conf = int(ocr_data['conf'][i])
        if text and conf > 15:
            lang_detected = detect_text_language(text)
            text_blocks.append(TextBlock(
                text=text, confidence=conf/100.0,
                x=ocr_data['left'][i], y=ocr_data['top'][i],
                width=ocr_data['width'][i], height=ocr_data['height'][i],
                language=lang_detected
            ))
            full_text_parts.append(text)

    full_text = ' '.join(full_text_parts)
    cleaned_text = clean_arabic_text(full_text)
    processing_time = time.time() - start_time
    logger.info(f"OCR extracted {len(text_blocks)} blocks.")
    return text_blocks, full_text, cleaned_text, processing_time

# Async notify MCP Core
async def notify_mcp_core(result: OCRResult):
    try:
        result_dict = result.model_dump()
        result_dict["created_at"] = result.created_at.isoformat()
        mcp_data = {
            "id": result.file_id,
            "service": "ocr",
            "status": "completed",
            "data": {"ocr_result": result_dict},
            "timestamp": datetime.now().isoformat()
        }
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.post("http://localhost:8000/context", json=mcp_data)
            if response.status_code == 200:
                logger.info(f"✅ Notified MCP Core for {result.file_id}")
            else:
                logger.warning(f"⚠️ MCP Core response {response.status_code}")
    except Exception as e:
        logger.warning(f"⚠️ MCP notify failed: {e}")

# Image OCR endpoint
@app.post("/process-image")
async def process_image(file: UploadFile = File(...), language: str = "ara+eng", page_number: int = 1):
    validate_file(file)
    if not file.content_type.startswith('image/'):
        raise HTTPException(status_code=400, detail="Upload an image")
    image_data = await file.read()
    text_blocks, full_text, cleaned_text, processing_time = extract_text_blocks(image_data, language)
    file_id = str(uuid.uuid4())
    result = OCRResult(
        file_id=file_id, original_filename=file.filename, page_number=page_number,
        text_blocks=text_blocks, full_text=full_text, cleaned_text=cleaned_text,
        language=language, processing_time=processing_time,
        metadata={"file_type": "image", "content_type": file.content_type}
    )
    ocr_database.add_result(result)
    ocr_database.stats["images_processed"] += 1
    await notify_mcp_core(result)
    return {"message": "OCR completed", "result": result, "preview": cleaned_text[:200]}

# PDF OCR endpoint
@app.post("/process-pdf-page")
async def process_pdf_page(file: UploadFile = File(...), page_number: int = 1, language: str = "ara+eng"):
    validate_file(file)
    if not file.filename.lower().endswith('.pdf'):
        raise HTTPException(status_code=400, detail="Upload a PDF")
    pdf_data = await file.read()

    with tempfile.NamedTemporaryFile(delete=False, suffix='.pdf') as temp_pdf:
        temp_pdf.write(pdf_data)
        temp_pdf_path = temp_pdf.name

    try:
        images = convert_from_path(temp_pdf_path, first_page=page_number, last_page=page_number, dpi=300)
        if not images:
            raise HTTPException(status_code=400, detail="PDF conversion failed")
        image = images[0]
        img_bytes = io.BytesIO()
        image.save(img_bytes, format='PNG')
        text_blocks, full_text, cleaned_text, processing_time = extract_text_blocks(img_bytes.getvalue(), language)

        file_id = str(uuid.uuid4())
        result = OCRResult(
            file_id=file_id, original_filename=file.filename, page_number=page_number,
            text_blocks=text_blocks, full_text=full_text, cleaned_text=cleaned_text,
            language=language, processing_time=processing_time,
            metadata={"file_type": "pdf", "page_number": page_number}
        )

        ocr_database.add_result(result)
        ocr_database.stats["pdfs_processed"] += 1
        await notify_mcp_core(result)
        return {"message": "PDF OCR completed", "result": result, "preview": cleaned_text[:200]}

    finally:
        if os.path.exists(temp_pdf_path):
            os.unlink(temp_pdf_path)

# Results endpoints
@app.get("/results")
async def list_results():
    return {"results": list(ocr_database.get_all_results().values()), "stats": ocr_database.get_stats()}

@app.get("/results/{file_id}")
async def get_result(file_id: str):
    result = ocr_database.get_result(file_id)
    if result:
        return result
    raise HTTPException(status_code=404, detail="OCR result not found")

@app.get("/stats")
async def get_stats():
    return ocr_database.get_stats()

# MCP Context Processing
@app.post("/process")
async def process_context(context: ContextPacket):
    """Process a context packet from MCP Core"""
    import time
    start_time = time.time()
    
    try:
        logger.info(f"Processing OCR context {context.id} from MCP Core")
        
        # Extract data from context
        file_info = context.data.get("file_info")
        processing_details = context.data.get("processing_details")
        
        if not file_info:
            logger.error("No file_info in context")
            return ProcessingResult(
                success=False,
                message="No file information provided in context",
                error="Missing file_info in context data",
                processing_time=time.time() - start_time
            )
        
        # Check if this file needs OCR (is_scanned = True)
        is_scanned = processing_details.get("is_scanned", True) if processing_details else True
        
        if not is_scanned:
            logger.info(f"File {file_info.get('file_id')} is not scanned, skipping OCR")
            return ProcessingResult(
                success=True,
                message="File contains text, OCR not needed",
                data={
                    "file_id": file_info.get("file_id"),
                    "ocr_needed": False,
                    "extracted_text": file_info.get("extracted_text", ""),
                    "next_service": "translation"
                },
                processing_time=time.time() - start_time
            )
        
        # Get file content for OCR processing
        file_content = context.data.get("file_content")
        file_data = context.data.get("file_data")
        filename = file_info.get("original_name", "unknown.pdf")
        
        if not file_content and not file_data:
            logger.error("No file content available for OCR")
            return ProcessingResult(
                success=False,
                message="No file content available for OCR processing",
                error="Missing file_content or file_data",
                processing_time=time.time() - start_time
            )
        
        # Handle base64 encoded content
        if file_content and isinstance(file_content, str):
            import base64
            try:
                file_bytes = base64.b64decode(file_content)
                logger.info(f"Decoded base64 content: {len(file_bytes)} bytes")
            except Exception as e:
                logger.error(f"Failed to decode base64 content: {e}")
                return ProcessingResult(
                    success=False,
                    message="Failed to decode file content",
                    error=str(e),
                    processing_time=time.time() - start_time
                )
        elif file_data:
            file_bytes = file_data if isinstance(file_data, bytes) else str(file_data).encode()
        else:
            return ProcessingResult(
                success=False,
                message="Invalid file content format",
                error="File content must be base64 string or bytes",
                processing_time=time.time() - start_time
            )
        
        try:
            # Determine if it's a PDF or image
            filename_lower = filename.lower()
            
            if filename_lower.endswith('.pdf'):
                # Process PDF - convert first page to image and OCR
                with tempfile.NamedTemporaryFile(delete=False, suffix='.pdf') as temp_pdf:
                    temp_pdf.write(file_bytes)
                    temp_pdf_path = temp_pdf.name
                
                try:
                    # Convert first page to image
                    images = convert_from_path(temp_pdf_path, first_page=1, last_page=1, dpi=300)
                    if not images:
                        raise Exception("PDF conversion failed")
                    
                    image = images[0]
                    img_bytes = io.BytesIO()
                    image.save(img_bytes, format='PNG')
                    
                    # Perform OCR on the image
                    text_blocks, full_text, cleaned_text, processing_time_ocr = extract_text_blocks(
                        img_bytes.getvalue(), language='ara+eng'
                    )
                    
                    page_number = 1
                    
                finally:
                    if os.path.exists(temp_pdf_path):
                        os.unlink(temp_pdf_path)
                        
            else:
                # Process as image directly
                text_blocks, full_text, cleaned_text, processing_time_ocr = extract_text_blocks(
                    file_bytes, language='ara+eng'
                )
                page_number = 1
            
            # Create OCR result
            file_id = file_info.get("file_id", str(uuid.uuid4()))
            result = OCRResult(
                file_id=file_id,
                original_filename=filename,
                page_number=page_number,
                text_blocks=text_blocks,
                full_text=full_text,
                cleaned_text=cleaned_text,
                language='ara+eng',
                processing_time=processing_time_ocr,
                metadata={
                    "file_type": "pdf" if filename_lower.endswith('.pdf') else "image",
                    "original_context_id": context.id,
                    "text_blocks_count": len(text_blocks)
                }
            )
            
            # Save to database
            ocr_database.add_result(result)
            
            # Update stats
            if filename_lower.endswith('.pdf'):
                ocr_database.stats["pdfs_processed"] += 1
            else:
                ocr_database.stats["images_processed"] += 1
            
            # Notify MCP Core
            await notify_mcp_core(result)
            
            total_processing_time = time.time() - start_time
            
            logger.info(f"Successfully processed OCR context {context.id} in {total_processing_time:.2f}s")
            logger.info(f"Extracted {len(text_blocks)} text blocks, {len(cleaned_text)} chars of cleaned text")
            
            # Prepare result data
            result_data = {
                "file_id": file_id,
                "original_context_id": context.id,
                "ocr_result": result.model_dump(),
                "processing_details": {
                    "text_blocks_found": len(text_blocks),
                    "cleaned_text_length": len(cleaned_text),
                    "language_detected": detect_text_language(cleaned_text),
                    "processing_time": processing_time_ocr
                },
                "extracted_text": cleaned_text,
                "next_service": "translation"
            }
            
            return ProcessingResult(
                success=True,
                message="OCR processing completed successfully",
                data=result_data,
                processing_time=total_processing_time
            )
            
        except Exception as e:
            logger.error(f"Error during OCR processing: {str(e)}")
            return ProcessingResult(
                success=False,
                message="OCR processing failed",
                error=str(e),
                processing_time=time.time() - start_time
            )
        
    except Exception as e:
        logger.error(f"Error processing OCR context {context.id}: {str(e)}")
        return ProcessingResult(
            success=False,
            message="Context processing failed",
            error=str(e),
            processing_time=time.time() - start_time
        )

# Health endpoint
@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "enhanced_ocr", "version": "2.0.0", "timestamp": datetime.now().isoformat()}

# Tesseract test
@app.get("/test-ocr")
async def test_ocr_setup():
    try:
        version = pytesseract.get_tesseract_version()
        languages = pytesseract.get_languages(config='')
        return {
            "tesseract_version": str(version),
            "arabic_supported": 'ara' in languages,
            "languages": languages,
            "status": "✅ OCR is configured"
        }
    except Exception as e:
        return {"error": str(e), "status": "⚠️ OCR setup needs fixing"}

if __name__ == "__main__":
    logger.info("🚀 Starting Enhanced MCP OCR Service...")
    uvicorn.run(app, host="0.0.0.0", port=8002, log_level="info", access_log=True) 