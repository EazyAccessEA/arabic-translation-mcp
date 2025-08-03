"""
Translation Service - Arabic to English translation for MCP Arabic Translation System
Clean, modular implementation following CLAUDE.md guidelines
"""

import time
import logging
from datetime import datetime
from typing import Dict, Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from mcp_core.logging_config import setup_logging
from mcp_core.schemas.context_packet import ContextPacket, ProcessingResult

from .models import TranslationRequest, TranslationResult, BatchTranslationRequest, BatchTranslationResult
from .glossary_manager import IslamicGlossary
from .ai_translator import AITranslationService
from .database import TranslationDatabase
from .context_processor import ContextProcessor
from .batch_processor import BatchTranslationProcessor, initialize_batch_processor
from .notifications import NotificationService

# Setup logging
logger = setup_logging("translation_service")

# Initialize FastAPI app
app = FastAPI(
    title="MCP Translation Service",
    version="2.0.0",
    description="Arabic to English translation with Islamic glossary",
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

# Initialize services following CLAUDE.md guidelines
glossary = IslamicGlossary()
ai_translator = AITranslationService()
translation_db = TranslationDatabase()
context_processor = ContextProcessor(ai_translator, glossary, translation_db)
batch_processor = initialize_batch_processor(glossary, ai_translator, translation_db)


async def translate_text_internal(request: TranslationRequest) -> TranslationResult:
    """Internal translation logic"""
    start_time = time.time()
    
    try:
        translated_text = ""
        used_terms = []
        translation_method = "unknown"
        
        if request.preserve_glossary:
            # Step 1: Try glossary-based translation first
            glossary_translated, used_terms = glossary.translate_with_glossary(request.text)
            
            # Calculate coverage
            words = request.text.split()
            coverage = len(used_terms) / max(len(words), 1) if words else 0
            
            if coverage > 0.3:  # If glossary covers >30%, use it
                translated_text = glossary_translated
                translation_method = "glossary"
                confidence = min(95.0, 70.0 + (coverage * 50.0))
            else:
                # Step 2: Fallback to AI translation
                ai_translated = await ai_translator.translate(request.text, request.context)
                translated_text = ai_translated
                translation_method = "ai"
                confidence = 85.0
        else:
            # Direct AI translation
            translated_text = await ai_translator.translate(request.text, request.context)
            translation_method = "ai"
            confidence = 85.0
        
        processing_time = time.time() - start_time
        
        # Create result
        result = TranslationResult(
            original_text=request.text,
            translated_text=translated_text,
            glossary_terms_used=used_terms,
            confidence=confidence,
            processing_time=processing_time
        )
        
        # Store in database
        translation_db.store_translation(result)
        
        # Send notifications
        await NotificationService.send_learning_data(
            request.text, translated_text, translation_method, confidence
        )
        
        return result
        
    except Exception as e:
        logger.error(f"Translation error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Translation failed: {str(e)}")


# API Endpoints
@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "service": "MCP Translation Service",
        "version": "2.0.0",
        "description": "Arabic to English translation with Islamic glossary",
        "status": "healthy",
        "glossary_loaded": len(glossary.glossary) > 0
    }


@app.post("/translate")
async def translate_text(request: TranslationRequest):
    """Translate Arabic text to English"""
    try:
        result = await translate_text_internal(request)
        
        # Send live update
        await NotificationService.send_live_update_notification(
            f"trans_{int(time.time())}",
            "glossary" if result.glossary_terms_used else "ai",
            result.confidence,
            result.processing_time,
            len(result.glossary_terms_used)
        )
        
        return result
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Translation endpoint error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/process")
async def process_context(context: ContextPacket):
    """Process context from other services"""
    try:
        result = await context_processor.process_context(context)
        return result
    except Exception as e:
        logger.error(f"Context processing error: {str(e)}")
        return ProcessingResult(
            success=False,
            message=f"Context processing failed: {str(e)}"
        )


@app.get("/translations")
async def list_translations():
    """List all translations"""
    return translation_db.get_all_translations()


@app.get("/translations/{translation_id}")
async def get_translation(translation_id: str):
    """Get specific translation"""
    translation = translation_db.get_translation(translation_id)
    if not translation:
        raise HTTPException(status_code=404, detail="Translation not found")
    return translation


@app.get("/glossary")
async def get_glossary():
    """Get glossary information"""
    return {
        "total_terms": len(glossary.glossary),
        "sample_terms": list(glossary.glossary.keys())[:10]
    }


@app.get("/stats")
async def get_stats():
    """Get service statistics"""
    return translation_db.get_stats()


@app.get("/memory")
async def get_memory_stats():
    """Get translation memory statistics"""
    return translation_db.get_memory_stats()


@app.get("/memory/search/{source_text}")
async def search_memory(source_text: str, threshold: float = 0.8):
    """Search translation memory"""
    try:
        results = translation_db.search_memory(source_text, threshold)
        return {
            "query": source_text,
            "threshold": threshold,
            "results": results
        }
    except Exception as e:
        logger.error(f"Memory search error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/memory/approve/{entry_id}")
async def approve_memory_entry(entry_id: str, scholar_name: str = "system"):
    """Approve a translation memory entry"""
    try:
        success = translation_db.approve_memory_entry(entry_id, scholar_name)
        if success:
            return {"message": "Memory entry approved"}
        else:
            raise HTTPException(status_code=404, detail="Memory entry not found")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Memory approval error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/glossary/suggestions/{text}")
async def get_glossary_suggestions(text: str):
    """Get glossary suggestions for text"""
    try:
        suggestions = glossary.get_suggestions(text)
        return {"text": text, "suggestions": suggestions}
    except Exception as e:
        logger.error(f"Glossary suggestions error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/batch/translate")
async def submit_batch_translation(request: BatchTranslationRequest):
    """Submit batch translation request"""
    try:
        batch_id = batch_processor.submit_batch(request)
        return {
            "batch_id": batch_id,
            "total_texts": len(request.texts),
            "status": "submitted"
        }
    except Exception as e:
        logger.error(f"Batch submission error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/batch/{batch_id}")
async def get_batch_status(batch_id: str):
    """Get batch translation status"""
    try:
        status = batch_processor.get_batch_status(batch_id)
        if not status:
            raise HTTPException(status_code=404, detail="Batch not found")
        return status
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Batch status error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/batch/stats")
async def get_batch_stats():
    """Get batch processing statistics"""
    try:
        return batch_processor.get_stats()
    except Exception as e:
        logger.error(f"Batch stats error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "translation",
        "timestamp": datetime.now().isoformat(),
        "glossary_terms": len(glossary.glossary),
        "total_translations": translation_db.get_stats().get("total_translations", 0)
    }


if __name__ == "__main__":
    import uvicorn
    logger.info("🚀 Starting Translation Service...")
    uvicorn.run(app, host="0.0.0.0", port=8004) 