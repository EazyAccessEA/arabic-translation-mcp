"""
Batch Translation Processor - High-throughput translation for multiple texts
Optimized for scholarly Islamic texts with parallel processing
"""

import asyncio
import logging
import time
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor
import uuid

logger = logging.getLogger(__name__)

@dataclass
class BatchTranslationRequest:
    """Request for batch translation"""
    id: str
    texts: List[str]
    preserve_glossary: bool = True
    context: Optional[str] = None
    priority: int = 5  # 1=highest, 10=lowest
    metadata: Dict[str, Any] = None

@dataclass
class BatchTranslationResult:
    """Result of batch translation"""
    request_id: str
    results: List[Dict[str, Any]]
    total_time: float
    average_time_per_text: float
    cache_hit_rate: float
    glossary_terms_used: int
    status: str
    timestamp: datetime

class BatchTranslationProcessor:
    """High-performance batch processor for Arabic translations"""
    
    def __init__(self, glossary_manager, ai_translator, translation_db):
        self.glossary_manager = glossary_manager
        self.ai_translator = ai_translator
        self.translation_db = translation_db
        self.active_batches = {}
        self.batch_queue = asyncio.Queue()
        self.worker_pool = ThreadPoolExecutor(max_workers=4)
        self.stats = {
            "total_batches_processed": 0,
            "total_texts_processed": 0,
            "average_batch_time": 0.0,
            "cache_efficiency": 0.0
        }
        
    async def submit_batch(self, texts: List[str], preserve_glossary: bool = True, 
                          context: Optional[str] = None, priority: int = 5,
                          metadata: Dict[str, Any] = None) -> str:
        """Submit a batch of texts for translation"""
        
        # Create batch request
        batch_id = str(uuid.uuid4())
        request = BatchTranslationRequest(
            id=batch_id,
            texts=texts,
            preserve_glossary=preserve_glossary,
            context=context,
            priority=priority,
            metadata=metadata or {}
        )
        
        # Add to queue and tracking
        await self.batch_queue.put(request)
        self.active_batches[batch_id] = {
            "status": "queued",
            "submitted_at": datetime.now(),
            "total_texts": len(texts)
        }
        
        logger.info(f"Batch {batch_id} submitted with {len(texts)} texts, priority {priority}")
        return batch_id
    
    async def process_batch(self, request: BatchTranslationRequest) -> BatchTranslationResult:
        """Process a batch of translations with optimizations"""
        start_time = time.time()
        
        # Update status
        self.active_batches[request.id]["status"] = "processing"
        self.active_batches[request.id]["started_at"] = datetime.now()
        
        logger.info(f"Processing batch {request.id} with {len(request.texts)} texts")
        
        results = []
        total_glossary_terms = 0
        cache_hits = 0
        
        # Group texts by similarity for better caching
        grouped_texts = self._group_similar_texts(request.texts)
        
        for group in grouped_texts:
            # Process each group in parallel
            group_results = await self._process_text_group(group, request)
            results.extend(group_results)
            
            # Count cache performance
            for result in group_results:
                total_glossary_terms += len(result.get("glossary_terms_used", []))
                if result.get("processing_time", 1.0) < 0.001:
                    cache_hits += 1
        
        processing_time = time.time() - start_time
        cache_hit_rate = cache_hits / len(request.texts) if request.texts else 0
        
        # Create final result
        batch_result = BatchTranslationResult(
            request_id=request.id,
            results=results,
            total_time=processing_time,
            average_time_per_text=processing_time / len(request.texts) if request.texts else 0,
            cache_hit_rate=cache_hit_rate,
            glossary_terms_used=total_glossary_terms,
            status="completed",
            timestamp=datetime.now()
        )
        
        # Update tracking
        self.active_batches[request.id]["status"] = "completed"
        self.active_batches[request.id]["completed_at"] = datetime.now()
        self.active_batches[request.id]["processing_time"] = processing_time
        
        # Update stats
        self._update_stats(batch_result)
        
        logger.info(f"Batch {request.id} completed: {len(results)} translations in {processing_time:.2f}s")
        return batch_result
    
    def _group_similar_texts(self, texts: List[str]) -> List[List[str]]:
        """Group similar texts for better cache utilization"""
        # Simple grouping by length and common words
        groups = []
        used_indices = set()
        
        for i, text in enumerate(texts):
            if i in used_indices:
                continue
                
            group = [text]
            used_indices.add(i)
            
            # Find similar texts
            text_words = set(text.split())
            for j, other_text in enumerate(texts[i+1:], start=i+1):
                if j in used_indices:
                    continue
                    
                other_words = set(other_text.split())
                similarity = len(text_words & other_words) / len(text_words | other_words) if text_words | other_words else 0
                
                if similarity > 0.3:  # 30% word overlap
                    group.append(other_text)
                    used_indices.add(j)
            
            groups.append(group)
        
        return groups
    
    async def _process_text_group(self, texts: List[str], request: BatchTranslationRequest) -> List[Dict[str, Any]]:
        """Process a group of similar texts efficiently"""
        tasks = []
        
        for text in texts:
            task = self._process_single_text(text, request)
            tasks.append(task)
        
        # Process in parallel
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Handle any exceptions
        processed_results = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                logger.error(f"Error processing text {i}: {result}")
                processed_results.append({
                    "original_text": texts[i],
                    "translated_text": texts[i],  # Fallback to original
                    "glossary_terms_used": [],
                    "confidence": 0.0,
                    "processing_time": 0.0,
                    "error": str(result)
                })
            else:
                processed_results.append(result)
        
        return processed_results
    
    async def _process_single_text(self, text: str, request: BatchTranslationRequest) -> Dict[str, Any]:
        """Process a single text with full translation pipeline"""
        start_time = time.time()
        
        try:
            if request.preserve_glossary:
                # Use glossary-first approach
                translated_text, used_terms = self.glossary_manager.translate_with_glossary(text)
                
                # Calculate coverage
                words = text.split()
                coverage = len(used_terms) / max(len(words), 1) if words else 0
                
                if coverage >= 0.3:  # Good glossary coverage
                    method = "glossary_primary"
                    confidence = 0.95
                else:
                    # Fallback to AI translation
                    ai_result = self.ai_translator.translate_with_ai(text, request.context)
                    if isinstance(ai_result, dict):
                        translated_text = ai_result.get("translated_text", text)
                        confidence = ai_result.get("confidence", 0.8)
                    else:
                        translated_text = str(ai_result)
                        confidence = 0.8
                    method = "ai_with_glossary_fallback"
            else:
                # AI-only translation
                ai_result = self.ai_translator.translate_with_ai(text, request.context)
                if isinstance(ai_result, dict):
                    translated_text = ai_result.get("translated_text", text)
                    confidence = ai_result.get("confidence", 0.8)
                else:
                    translated_text = str(ai_result)
                    confidence = 0.8
                used_terms = []
                method = "ai_only"
            
            processing_time = time.time() - start_time
            
            return {
                "original_text": text,
                "translated_text": translated_text,
                "glossary_terms_used": used_terms,
                "confidence": confidence,
                "processing_time": processing_time,
                "method": method
            }
            
        except Exception as e:
            logger.error(f"Error processing text: {e}")
            return {
                "original_text": text,
                "translated_text": text,  # Fallback
                "glossary_terms_used": [],
                "confidence": 0.0,
                "processing_time": time.time() - start_time,
                "error": str(e)
            }
    
    def _update_stats(self, result: BatchTranslationResult):
        """Update processor statistics"""
        self.stats["total_batches_processed"] += 1
        self.stats["total_texts_processed"] += len(result.results)
        
        # Update average batch time
        total_time = self.stats["average_batch_time"] * (self.stats["total_batches_processed"] - 1)
        total_time += result.total_time
        self.stats["average_batch_time"] = total_time / self.stats["total_batches_processed"]
        
        # Update cache efficiency
        total_efficiency = self.stats["cache_efficiency"] * (self.stats["total_batches_processed"] - 1)
        total_efficiency += result.cache_hit_rate
        self.stats["cache_efficiency"] = total_efficiency / self.stats["total_batches_processed"]
    
    async def get_batch_status(self, batch_id: str) -> Optional[Dict[str, Any]]:
        """Get status of a specific batch"""
        return self.active_batches.get(batch_id)
    
    def get_queue_stats(self) -> Dict[str, Any]:
        """Get queue and processing statistics"""
        return {
            "queue_size": self.batch_queue.qsize(),
            "active_batches": len([b for b in self.active_batches.values() if b["status"] == "processing"]),
            "total_batches": len(self.active_batches),
            "processing_stats": self.stats
        }
    
    async def start_batch_worker(self):
        """Start the batch processing worker"""
        logger.info("Starting batch translation worker")
        
        while True:
            try:
                # Get next batch from queue (with timeout)
                request = await asyncio.wait_for(self.batch_queue.get(), timeout=1.0)
                
                # Process the batch
                result = await self.process_batch(request)
                
                # Store result for retrieval
                self.active_batches[request.id]["result"] = result
                
            except asyncio.TimeoutError:
                # No batches in queue, continue waiting
                continue
            except Exception as e:
                logger.error(f"Error in batch worker: {e}")
                await asyncio.sleep(1)

# Global batch processor instance
batch_processor: Optional[BatchTranslationProcessor] = None

def initialize_batch_processor(glossary_manager, ai_translator, translation_db) -> BatchTranslationProcessor:
    """Initialize the global batch processor"""
    global batch_processor
    batch_processor = BatchTranslationProcessor(glossary_manager, ai_translator, translation_db)
    logger.info("Batch translation processor initialized")
    return batch_processor

def get_batch_processor() -> Optional[BatchTranslationProcessor]:
    """Get the global batch processor instance"""
    return batch_processor