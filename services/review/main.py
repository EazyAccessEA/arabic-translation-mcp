"""
Scholar Review Service - Translation quality assessment and approval workflow
Handles scholarly review of translations with quality metrics and approval queue
"""

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional
from datetime import datetime
import httpx
import logging
import uuid
import json
import os
from dataclasses import dataclass
from enum import Enum

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("review_service")

class ReviewStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    NEEDS_REVISION = "needs_revision"

class QualityScore(BaseModel):
    accuracy: float = Field(..., ge=0, le=100, description="Translation accuracy score")
    fluency: float = Field(..., ge=0, le=100, description="English fluency score")
    theological_precision: float = Field(..., ge=0, le=100, description="Theological precision score")
    glossary_compliance: float = Field(..., ge=0, le=100, description="Glossary term compliance")
    overall_score: float = Field(..., ge=0, le=100, description="Overall quality score")

class TranslationReview(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    translation_id: str = Field(..., description="ID of the translation being reviewed")
    original_text: str = Field(..., description="Original Arabic text")
    translated_text: str = Field(..., description="Translated English text")
    scholar_id: Optional[str] = Field(None, description="ID of reviewing scholar")
    status: ReviewStatus = Field(default=ReviewStatus.PENDING, description="Review status")
    quality_score: Optional[QualityScore] = Field(None, description="Quality assessment")
    comments: Optional[str] = Field(None, description="Scholar comments")
    created_at: datetime = Field(default_factory=datetime.now)
    reviewed_at: Optional[datetime] = Field(None, description="When review was completed")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional metadata")

class ReviewRequest(BaseModel):
    translation_id: str
    original_text: str
    translated_text: str
    metadata: Dict[str, Any] = Field(default_factory=dict)

class ScholarApproval(BaseModel):
    review_id: str
    scholar_id: str
    status: ReviewStatus
    quality_score: QualityScore
    comments: Optional[str] = None

class TranslationMemoryEntry(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    source_text: str = Field(..., description="Original Arabic text")
    target_text: str = Field(..., description="Approved English translation")
    quality_score: QualityScore = Field(..., description="Quality assessment")
    usage_count: int = Field(default=0, description="Number of times used")
    approved_by: str = Field(..., description="Scholar who approved")
    approved_at: datetime = Field(default_factory=datetime.now)
    context: Optional[str] = Field(None, description="Translation context")
    tags: List[str] = Field(default_factory=list, description="Categorization tags")

# Initialize FastAPI app
app = FastAPI(
    title="Scholar Review Service",
    description="Translation quality assessment and scholar approval workflow",
    version="2.0.0",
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

# In-memory storage (in production, use PostgreSQL)
reviews_db: Dict[str, TranslationReview] = {}
translation_memory: Dict[str, TranslationMemoryEntry] = {}
approval_queue: List[str] = []

class QualityAssessmentEngine:
    """AI-powered quality assessment for translations"""
    
    def __init__(self):
        self.logger = logging.getLogger("quality_engine")
        
    async def assess_quality(self, original_text: str, translated_text: str) -> QualityScore:
        """Assess translation quality using AI and rule-based metrics"""
        
        # Initialize scores
        accuracy = 0.0
        fluency = 0.0
        theological_precision = 0.0
        glossary_compliance = 0.0
        
        try:
            # Rule-based assessment
            accuracy = self._assess_accuracy(original_text, translated_text)
            fluency = self._assess_fluency(translated_text)
            theological_precision = self._assess_theological_precision(original_text, translated_text)
            glossary_compliance = self._assess_glossary_compliance(original_text, translated_text)
            
            # Calculate overall score (weighted average)
            overall_score = (
                accuracy * 0.3 +
                fluency * 0.25 +
                theological_precision * 0.3 +
                glossary_compliance * 0.15
            )
            
            return QualityScore(
                accuracy=round(accuracy, 2),
                fluency=round(fluency, 2),
                theological_precision=round(theological_precision, 2),
                glossary_compliance=round(glossary_compliance, 2),
                overall_score=round(overall_score, 2)
            )
            
        except Exception as e:
            self.logger.error(f"Quality assessment failed: {e}")
            return QualityScore(
                accuracy=50.0,
                fluency=50.0,
                theological_precision=50.0,
                glossary_compliance=50.0,
                overall_score=50.0
            )
    
    def _assess_accuracy(self, original: str, translated: str) -> float:
        """Assess translation accuracy"""
        # Simple length-based assessment (in production, use AI)
        if not original or not translated:
            return 0.0
        
        # Basic checks
        score = 70.0  # Base score
        
        # Length ratio check
        orig_words = len(original.split())
        trans_words = len(translated.split())
        if orig_words > 0:
            ratio = trans_words / orig_words
            if 0.5 <= ratio <= 2.0:
                score += 20.0
            elif 0.3 <= ratio <= 3.0:
                score += 10.0
        
        return min(score, 100.0)
    
    def _assess_fluency(self, translated: str) -> float:
        """Assess English fluency"""
        if not translated:
            return 0.0
        
        score = 70.0  # Base score
        
        # Basic fluency checks
        words = translated.split()
        if len(words) > 0:
            # Check for proper capitalization
            if translated[0].isupper():
                score += 10.0
            
            # Check for proper punctuation
            if translated.endswith(('.', '!', '?')):
                score += 10.0
            
            # Check for reasonable word length
            avg_word_length = sum(len(word) for word in words) / len(words)
            if 3 <= avg_word_length <= 8:
                score += 10.0
        
        return min(score, 100.0)
    
    def _assess_theological_precision(self, original: str, translated: str) -> float:
        """Assess theological precision"""
        score = 75.0  # Base score for Islamic texts
        
        # Check for key Islamic terms
        islamic_terms = [
            'allah', 'god', 'prayer', 'worship', 'faith', 'belief',
            'prophet', 'messenger', 'quran', 'hadith', 'sunnah',
            'halal', 'haram', 'shariah', 'fiqh', 'tafsir'
        ]
        
        translated_lower = translated.lower()
        found_terms = sum(1 for term in islamic_terms if term in translated_lower)
        score += min(found_terms * 5, 20)
        
        return min(score, 100.0)
    
    def _assess_glossary_compliance(self, original: str, translated: str) -> float:
        """Assess glossary term compliance"""
        score = 60.0  # Base score
        
        # Check for glossary terms (simplified)
        glossary_terms = [
            'bismillah', 'alhamdulillah', 'inshallah', 'mashallah',
            'subhanallah', 'astaghfirullah', 'jazakallah'
        ]
        
        translated_lower = translated.lower()
        found_terms = sum(1 for term in glossary_terms if term in translated_lower)
        score += min(found_terms * 10, 30)
        
        return min(score, 100.0)

# Initialize components
quality_engine = QualityAssessmentEngine()

# API Endpoints
@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "service": "scholar_review",
        "version": "2.0.0",
        "status": "operational",
        "timestamp": datetime.now().isoformat()
    }

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "scholar_review",
        "version": "2.0.0",
        "timestamp": datetime.now().isoformat(),
        "queue_size": len(approval_queue),
        "memory_entries": len(translation_memory)
    }

@app.post("/review", response_model=TranslationReview)
async def create_review(request: ReviewRequest, background_tasks: BackgroundTasks):
    """Create a new translation review"""
    try:
        # Create review entry
        review = TranslationReview(
            translation_id=request.translation_id,
            original_text=request.original_text,
            translated_text=request.translated_text,
            metadata=request.metadata
        )
        
        # Add to approval queue
        approval_queue.append(review.id)
        reviews_db[review.id] = review
        
        # Start quality assessment in background
        background_tasks.add_task(assess_quality_background, review.id)
        
        logger.info(f"Created review {review.id} for translation {request.translation_id}")
        
        return review
        
    except Exception as e:
        logger.error(f"Failed to create review: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to create review: {str(e)}")

async def assess_quality_background(review_id: str):
    """Background task to assess translation quality"""
    try:
        review = reviews_db.get(review_id)
        if not review:
            return
        
        # Assess quality
        quality_score = await quality_engine.assess_quality(
            review.original_text, 
            review.translated_text
        )
        
        # Update review with quality score
        review.quality_score = quality_score
        reviews_db[review_id] = review
        
        logger.info(f"Quality assessment completed for review {review_id}: {quality_score.overall_score}")
        
    except Exception as e:
        logger.error(f"Quality assessment failed for review {review_id}: {e}")

@app.get("/queue")
async def get_approval_queue():
    """Get current approval queue"""
    queue_items = []
    for review_id in approval_queue:
        review = reviews_db.get(review_id)
        if review:
            queue_items.append({
                "id": review.id,
                "translation_id": review.translation_id,
                "original_text": review.original_text[:100] + "..." if len(review.original_text) > 100 else review.original_text,
                "translated_text": review.translated_text[:100] + "..." if len(review.translated_text) > 100 else review.translated_text,
                "status": review.status,
                "quality_score": review.quality_score.dict() if review.quality_score else None,
                "created_at": review.created_at.isoformat(),
                "metadata": review.metadata
            })
    
    return {
        "queue_size": len(approval_queue),
        "items": queue_items
    }

@app.post("/approve/{review_id}")
async def approve_translation(review_id: str, approval: ScholarApproval):
    """Approve or reject a translation"""
    try:
        review = reviews_db.get(review_id)
        if not review:
            raise HTTPException(status_code=404, detail="Review not found")
        
        # Update review
        review.scholar_id = approval.scholar_id
        review.status = approval.status
        review.quality_score = approval.quality_score
        review.comments = approval.comments
        review.reviewed_at = datetime.now()
        
        # Remove from queue
        if review_id in approval_queue:
            approval_queue.remove(review_id)
        
        # If approved, add to translation memory
        if approval.status == ReviewStatus.APPROVED:
            memory_entry = TranslationMemoryEntry(
                source_text=review.original_text,
                target_text=review.translated_text,
                quality_score=approval.quality_score,
                approved_by=approval.scholar_id,
                context=review.metadata.get("context"),
                tags=review.metadata.get("tags", [])
            )
            translation_memory[memory_entry.id] = memory_entry
        
        reviews_db[review_id] = review
        
        logger.info(f"Review {review_id} {approval.status} by scholar {approval.scholar_id}")
        
        return {
            "status": "success",
            "review_id": review_id,
            "action": approval.status,
            "added_to_memory": approval.status == ReviewStatus.APPROVED
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to approve review {review_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to approve review: {str(e)}")

@app.get("/memory")
async def get_translation_memory():
    """Get translation memory entries"""
    entries = []
    for entry in translation_memory.values():
        entries.append({
            "id": entry.id,
            "source_text": entry.source_text,
            "target_text": entry.target_text,
            "quality_score": entry.quality_score.dict(),
            "usage_count": entry.usage_count,
            "approved_by": entry.approved_by,
            "approved_at": entry.approved_at.isoformat(),
            "context": entry.context,
            "tags": entry.tags
        })
    
    return {
        "total_entries": len(translation_memory),
        "entries": entries
    }

@app.get("/memory/search/{query}")
async def search_translation_memory(query: str):
    """Search translation memory"""
    matches = []
    query_lower = query.lower()
    
    for entry in translation_memory.values():
        # Search in source and target text
        if (query_lower in entry.source_text.lower() or 
            query_lower in entry.target_text.lower()):
            matches.append({
                "id": entry.id,
                "source_text": entry.source_text,
                "target_text": entry.target_text,
                "quality_score": entry.quality_score.dict(),
                "usage_count": entry.usage_count,
                "similarity": 0.8  # Placeholder similarity score
            })
    
    return {
        "query": query,
        "total_matches": len(matches),
        "matches": matches
    }

@app.get("/stats")
async def get_review_stats():
    """Get review service statistics"""
    total_reviews = len(reviews_db)
    pending_reviews = len([r for r in reviews_db.values() if r.status == ReviewStatus.PENDING])
    approved_reviews = len([r for r in reviews_db.values() if r.status == ReviewStatus.APPROVED])
    rejected_reviews = len([r for r in reviews_db.values() if r.status == ReviewStatus.REJECTED])
    
    # Calculate average quality scores
    quality_scores = [r.quality_score.overall_score for r in reviews_db.values() if r.quality_score]
    avg_quality = sum(quality_scores) / len(quality_scores) if quality_scores else 0
    
    return {
        "total_reviews": total_reviews,
        "pending_reviews": pending_reviews,
        "approved_reviews": approved_reviews,
        "rejected_reviews": rejected_reviews,
        "queue_size": len(approval_queue),
        "memory_entries": len(translation_memory),
        "average_quality_score": round(avg_quality, 2),
        "timestamp": datetime.now().isoformat()
    }

if __name__ == "__main__":
    import uvicorn
    logger.info("🚀 Starting Scholar Review Service...")
    uvicorn.run(app, host="0.0.0.0", port=8005) 