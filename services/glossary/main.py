"""
Glossary & Translation Memory MCP Service
Dedicated MCP agent for maintaining translation memory and glossary enforcement
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import json
import httpx
from datetime import datetime
import logging
from typing import Dict, List, Optional, Any
import uvicorn
import uuid

from mcp_core.logging_config import setup_logging
from mcp_core.schemas.context_packet import ContextPacket, ProcessingResult
from .auto_learning import auto_learning

# Setup logging
logger = setup_logging("glossary_service")

app = FastAPI(
    title="MCP Glossary & Translation Memory Service",
    version="2.0.0", 
    description="Dedicated service for Islamic glossary and translation memory management",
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
class GlossaryTerm(BaseModel):
    arabic: str = Field(..., description="Arabic term")
    translation: str = Field(..., description="English translation")
    transliteration: str = Field(..., description="Transliteration")
    category: str = Field(..., description="Term category")
    preserve: bool = Field(default=True, description="Whether to preserve in translation")
    context_sensitive: bool = Field(default=False, description="Whether translation varies by context")
    alternatives: List[str] = Field(default_factory=list, description="Alternative translations")
    notes: Optional[str] = Field(default=None, description="Usage notes")
    source: Optional[str] = Field(default=None, description="Source reference")
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)

class TranslationMemoryEntry(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    source_text: str = Field(..., description="Original Arabic text")
    target_text: str = Field(..., description="English translation")
    context: Optional[str] = Field(default=None, description="Translation context")
    quality_score: float = Field(default=0.0, description="Translation quality score")
    translator: Optional[str] = Field(default=None, description="Translator/system")
    approved: bool = Field(default=False, description="Whether approved by scholar")
    tags: List[str] = Field(default_factory=list, description="Categorization tags")
    created_at: datetime = Field(default_factory=datetime.now)
    approved_at: Optional[datetime] = Field(default=None)

class GlossaryUpdate(BaseModel):
    updates: List[GlossaryTerm] = Field(..., description="Glossary updates")
    update_type: str = Field(default="live", description="Type of update")
    scholar_approved: bool = Field(default=False, description="Scholar approval status")

# In-memory storage (would be database in production)
class GlossaryDatabase:
    def __init__(self):
        self.glossary: Dict[str, GlossaryTerm] = {}
        self.translation_memory: Dict[str, TranslationMemoryEntry] = {}
        self.usage_stats = {
            "total_terms": 0,
            "total_translations": 0,
            "categories": {},
            "recent_updates": []
        }
        self._load_default_glossary()
    
    def _load_default_glossary(self):
        """Load default Islamic glossary"""
        default_terms = [
            {
                "arabic": "الله",
                "translation": "Allah",
                "transliteration": "Allāh",
                "category": "divine_name",
                "preserve": True,
                "context_sensitive": False,
                "notes": "The proper name of God in Islam, never translated"
            },
            {
                "arabic": "القرآن",
                "translation": "the Qurʾān",
                "transliteration": "al-Qurʾān",
                "category": "scripture",
                "preserve": True,
                "context_sensitive": False,
                "notes": "The Holy Quran"
            },
            {
                "arabic": "الصلاة",
                "translation": "Ṣalāh",
                "transliteration": "aṣ-Ṣalāh",
                "category": "worship",
                "preserve": True,
                "context_sensitive": True,
                "alternatives": ["prayer", "ritual prayer"],
                "notes": "Formal Islamic prayer"
            },
            {
                "arabic": "التوحيد",
                "translation": "Tawḥīd",
                "transliteration": "at-Tawḥīd",
                "category": "theology",
                "preserve": True,
                "context_sensitive": False,
                "notes": "Islamic monotheism, unity of Allah"
            }
        ]
        
        for term_data in default_terms:
            term = GlossaryTerm(**term_data)
            self.glossary[term.arabic] = term
        
        self.usage_stats["total_terms"] = len(self.glossary)
        logger.info(f"Loaded {len(self.glossary)} default glossary terms")
    
    def add_term(self, term: GlossaryTerm) -> bool:
        """Add or update glossary term"""
        term.updated_at = datetime.now()
        self.glossary[term.arabic] = term
        self.usage_stats["total_terms"] = len(self.glossary)
        
        # Update category stats
        if term.category not in self.usage_stats["categories"]:
            self.usage_stats["categories"][term.category] = 0
        self.usage_stats["categories"][term.category] += 1
        
        return True
    
    def get_term(self, arabic: str) -> Optional[GlossaryTerm]:
        """Get glossary term by Arabic text"""
        return self.glossary.get(arabic)
    
    def search_terms(self, query: str, category: Optional[str] = None) -> List[GlossaryTerm]:
        """Search glossary terms"""
        results = []
        for term in self.glossary.values():
            if category and term.category != category:
                continue
            
            if (query.lower() in term.arabic.lower() or 
                query.lower() in term.translation.lower() or
                query.lower() in term.transliteration.lower()):
                results.append(term)
        
        return results
    
    def add_translation_memory(self, entry: TranslationMemoryEntry) -> bool:
        """Add entry to translation memory"""
        self.translation_memory[entry.id] = entry
        self.usage_stats["total_translations"] = len(self.translation_memory)
        return True
    
    def search_translation_memory(self, source_text: str, threshold: float = 0.8) -> List[TranslationMemoryEntry]:
        """Search translation memory for similar translations"""
        # Simple exact match (would use fuzzy matching in production)
        results = []
        for entry in self.translation_memory.values():
            if source_text in entry.source_text or entry.source_text in source_text:
                results.append(entry)
        return results

# Global database
glossary_db = GlossaryDatabase()

@app.get("/")
async def root():
    """Root endpoint"""
    stats = glossary_db.usage_stats
    return {
        "message": "MCP Glossary & Translation Memory Service",
        "version": "2.0.0",
        "glossary_terms": stats["total_terms"],
        "translation_memory": stats["total_translations"],
        "categories": len(stats["categories"]),
        "timestamp": datetime.now().isoformat()
    }

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "glossary",
        "version": "2.0.0",
        "timestamp": datetime.now().isoformat(),
        "terms_loaded": len(glossary_db.glossary)
    }

@app.get("/stats")
async def get_stats():
    """Get comprehensive service statistics"""
    return glossary_db.usage_stats

@app.post("/process")
async def process_context(context: ContextPacket):
    """Process MCP context for glossary enforcement"""
    import time
    start_time = time.time()
    
    try:
        logger.info(f"Processing glossary context {context.id}")
        
        # Extract text data from context
        text_data = context.data.get("text")
        translation_data = context.data.get("translation_result")
        
        if not text_data and not translation_data:
            return ProcessingResult(
                success=False,
                message="No text or translation data provided",
                error="Missing text data in context",
                processing_time=time.time() - start_time
            )
        
        # Apply glossary enforcement
        if translation_data:
            original_text = translation_data.get("original_text", "")
            translated_text = translation_data.get("translated_text", "")
            
            # Enforce glossary on translation
            enforced_translation = await enforce_glossary_live(original_text, translated_text)
            
            # Store in translation memory if quality is good
            if enforced_translation.get("quality_score", 0) >= 0.7:
                tm_entry = TranslationMemoryEntry(
                    source_text=original_text,
                    target_text=enforced_translation["enforced_text"],
                    context=context.data.get("context", "general"),
                    quality_score=enforced_translation["quality_score"],
                    translator="mcp_system",
                    approved=False,
                    tags=["auto_generated"]
                )
                glossary_db.add_translation_memory(tm_entry)
            
            result_data = {
                "glossary_enforcement": enforced_translation,
                "translation_memory_stored": enforced_translation.get("quality_score", 0) >= 0.7,
                "processing_details": {
                    "terms_applied": enforced_translation.get("terms_applied", 0),
                    "quality_score": enforced_translation.get("quality_score", 0),
                    "theological_compliance": enforced_translation.get("theological_compliance", False)
                }
            }
        else:
            # Process text for glossary analysis
            analysis = await analyze_text_for_glossary(text_data)
            result_data = {
                "text_analysis": analysis,
                "recommended_terms": analysis.get("recommended_terms", [])
            }
        
        # Notify MCP Core
        await notify_mcp_core(context.id, result_data)
        
        return ProcessingResult(
            success=True,
            message="Glossary processing completed successfully",
            data=result_data,
            processing_time=time.time() - start_time
        )
        
    except Exception as e:
        logger.error(f"Error processing glossary context {context.id}: {str(e)}")
        return ProcessingResult(
            success=False,
            message="Glossary processing failed",
            error=str(e),
            processing_time=time.time() - start_time
        )

@app.get("/glossary")
async def get_glossary(category: Optional[str] = None):
    """Get complete glossary or by category"""
    if category:
        terms = [term for term in glossary_db.glossary.values() if term.category == category]
    else:
        terms = list(glossary_db.glossary.values())
    
    return {
        "terms": terms,
        "total": len(terms),
        "categories": list(glossary_db.usage_stats["categories"].keys())
    }

@app.post("/glossary/update")
async def update_glossary(update: GlossaryUpdate):
    """Update glossary with live changes"""
    try:
        updated_count = 0
        for term in update.updates:
            if glossary_db.add_term(term):
                updated_count += 1
        
        # Record update in stats
        glossary_db.usage_stats["recent_updates"].append({
            "timestamp": datetime.now().isoformat(),
            "terms_updated": updated_count,
            "update_type": update.update_type,
            "scholar_approved": update.scholar_approved
        })
        
        # Keep only last 10 updates
        if len(glossary_db.usage_stats["recent_updates"]) > 10:
            glossary_db.usage_stats["recent_updates"] = glossary_db.usage_stats["recent_updates"][-10:]
        
        return {
            "status": "success",
            "terms_updated": updated_count,
            "total_terms": len(glossary_db.glossary)
        }
        
    except Exception as e:
        logger.error(f"Glossary update failed: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/glossary/search")
async def search_glossary(q: str, category: Optional[str] = None):
    """Search glossary terms"""
    results = glossary_db.search_terms(q, category)
    return {
        "results": results,
        "total": len(results),
        "query": q
    }

@app.get("/translation-memory")
async def get_translation_memory(limit: int = 100):
    """Get translation memory entries"""
    entries = list(glossary_db.translation_memory.values())[-limit:]
    return {
        "entries": entries,
        "total": len(glossary_db.translation_memory)
    }

@app.post("/translation-memory/search")
async def search_translation_memory(query: Dict[str, str]):
    """Search translation memory"""
    source_text = query.get("source_text", "")
    results = glossary_db.search_translation_memory(source_text)
    
    return {
        "results": results,
        "total": len(results)
    }

async def enforce_glossary_live(original_text: str, translated_text: str) -> Dict[str, Any]:
    """Enforce glossary rules on translation in real-time"""
    try:
        enforced_text = translated_text
        terms_applied = 0
        quality_adjustments = 0
        
        # Apply each glossary term
        for arabic_term, term_data in glossary_db.glossary.items():
            if arabic_term in original_text:
                # Check if proper translation is used
                expected_translation = term_data.translation
                
                # Common mistranslations to fix
                mistranslations = {
                    "God": "Allah" if arabic_term == "الله" else expected_translation,
                    "prayer": "Ṣalāh" if arabic_term == "الصلاة" else expected_translation,
                    "Quran": "Qurʾān" if arabic_term == "القرآن" else expected_translation
                }
                
                for wrong, correct in mistranslations.items():
                    if wrong in enforced_text and arabic_term in original_text:
                        enforced_text = enforced_text.replace(wrong, correct)
                        terms_applied += 1
                        quality_adjustments += 0.1
        
        # Calculate quality score
        base_quality = 0.8
        quality_score = min(1.0, base_quality + quality_adjustments)
        theological_compliance = quality_score >= 0.9
        
        return {
            "original_text": original_text,
            "input_translation": translated_text,
            "enforced_text": enforced_text,
            "terms_applied": terms_applied,
            "quality_score": quality_score,
            "theological_compliance": theological_compliance,
            "improvements_made": enforced_text != translated_text
        }
        
    except Exception as e:
        logger.error(f"Glossary enforcement failed: {e}")
        return {
            "original_text": original_text,
            "enforced_text": translated_text,
            "terms_applied": 0,
            "quality_score": 0.5,
            "error": str(e)
        }

async def analyze_text_for_glossary(text: str) -> Dict[str, Any]:
    """Analyze text for glossary term recommendations"""
    try:
        found_terms = []
        recommended_terms = []
        
        for arabic_term, term_data in glossary_db.glossary.items():
            if arabic_term in text:
                found_terms.append({
                    "arabic": arabic_term,
                    "translation": term_data.translation,
                    "category": term_data.category
                })
        
        return {
            "text": text,
            "found_terms": found_terms,
            "recommended_terms": recommended_terms,
            "glossary_coverage": len(found_terms) / max(1, len(text.split())) * 100
        }
        
    except Exception as e:
        logger.error(f"Text analysis failed: {e}")
        return {
            "text": text,
            "found_terms": [],
            "error": str(e)
        }

@app.post("/learning/analyze")
async def analyze_translation_for_learning(request: Dict[str, Any]):
    """Analyze a translation to discover new terms for the glossary"""
    try:
        original_text = request.get("original_text", "")
        translated_text = request.get("translated_text", "")
        method = request.get("method", "unknown")
        confidence = request.get("confidence", 0.0)
        
        # Use auto-learning system to analyze
        auto_learning.analyze_translation_request(original_text, translated_text, method, confidence)
        
        return {
            "status": "analyzed",
            "terms_discovered": len(auto_learning.discovered_terms),
            "total_analyzed": sum(auto_learning.term_frequency.values())
        }
        
    except Exception as e:
        logger.error(f"Learning analysis failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/learning/suggestions")
async def get_glossary_suggestions(min_frequency: int = 2, min_priority: float = 60.0):
    """Get high-priority terms suggested for glossary addition"""
    try:
        suggestions = auto_learning.get_high_priority_suggestions(min_frequency, min_priority)
        return {
            "suggestions": suggestions,
            "total_suggestions": len(suggestions),
            "criteria": {
                "min_frequency": min_frequency,
                "min_priority": min_priority
            }
        }
    except Exception as e:
        logger.error(f"Failed to get suggestions: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/learning/review/{term}")
async def review_suggested_term(term: str, action: str, scholar_notes: str = ""):
    """Mark a suggested term as reviewed by a scholar"""
    try:
        if action not in ["approved", "rejected", "needs_revision"]:
            raise HTTPException(status_code=400, detail="Action must be: approved, rejected, or needs_revision")
        
        auto_learning.mark_term_reviewed(term, action, scholar_notes)
        
        return {
            "status": "reviewed",
            "term": term,
            "action": action,
            "scholar_notes": scholar_notes
        }
        
    except Exception as e:
        logger.error(f"Term review failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/learning/export")
async def export_learning_data():
    """Export all learning data for scholar review"""
    try:
        export_data = auto_learning.export_suggestions_for_scholar_review()
        return export_data
    except Exception as e:
        logger.error(f"Export failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/learning/stats")
async def get_learning_statistics():
    """Get comprehensive learning system statistics"""
    try:
        stats = auto_learning.get_learning_statistics()
        return stats
    except Exception as e:
        logger.error(f"Stats retrieval failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))

async def notify_mcp_core(context_id: str, result_data: Dict[str, Any]):
    """Notify MCP Core about glossary processing completion"""
    try:
        mcp_data = {
            "id": f"glossary_{context_id}",
            "service": "glossary",
            "status": "completed",
            "data": result_data,
            "timestamp": datetime.now().isoformat()
        }
        
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.post("http://localhost:8000/context", json=mcp_data)
            
            if response.status_code == 200:
                logger.info(f"Notified MCP Core about glossary processing {context_id}")
            else:
                logger.warning(f"Failed to notify MCP Core: {response.status_code}")
                
    except Exception as e:
        logger.warning(f"Could not notify MCP Core: {str(e)}")

if __name__ == "__main__":
    logger.info("Starting MCP Glossary & Translation Memory Service...")
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8007,
        log_level="info",
        access_log=True
    )