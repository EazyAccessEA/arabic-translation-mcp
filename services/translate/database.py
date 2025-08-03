"""
Translation Database - Enhanced translation memory with MCP glossary integration
Follows CLAUDE.md guidelines for clean code organization
"""

import logging
import httpx
import uuid
from datetime import datetime
from typing import Dict, List, Optional, Any, Tuple
import asyncio

logger = logging.getLogger(__name__)

class TranslationMemoryEntry:
    """Individual translation memory entry"""
    
    def __init__(self, source_text: str, target_text: str, context: Optional[str] = None, 
                 quality_score: float = 0.0, translator: str = "mcp_system", **kwargs):
        self.id = str(uuid.uuid4())
        self.source_text = source_text
        self.target_text = target_text
        self.context = context or "general"
        self.quality_score = quality_score
        self.translator = translator
        self.approved = kwargs.get("approved", False)
        self.tags = kwargs.get("tags", [])
        self.created_at = datetime.now()
        self.approved_at = kwargs.get("approved_at")
        self.usage_count = 0
        self.last_used = None

class TranslationDatabase:
    """Enhanced translation database with memory and glossary integration"""
    
    def __init__(self):
        self.translations = {}
        self.translation_memory: Dict[str, TranslationMemoryEntry] = {}
        self.glossary_service_url = "http://localhost:8007"
        self.stats = {
            "total_translations": 0,
            "total_processing_time": 0.0,
            "average_confidence": 0.0,
            "memory_hits": 0,
            "memory_entries": 0,
            "theological_accuracy": 0.0
        }
        logger.info("Enhanced translation database initialized with memory support")
    
    def add_translation(self, translation_id: str, result):
        """Add translation to database and update memory"""
        self.translations[translation_id] = result
        self.stats["total_translations"] += 1
        self.stats["total_processing_time"] += result.processing_time
        self.stats["average_confidence"] = (
            (self.stats["average_confidence"] * (self.stats["total_translations"] - 1) + result.confidence) 
            / self.stats["total_translations"]
        )
        
        # Add to translation memory if quality is sufficient
        if result.confidence >= 0.7:
            self.add_to_memory(
                source_text=result.original_text,
                target_text=result.translated_text,
                context=getattr(result, 'context', 'general'),
                quality_score=result.confidence,
                translator="mcp_system"
            )
        
        logger.debug(f"Added translation {translation_id} to database")
    
    def add_to_memory(self, source_text: str, target_text: str, context: str = "general",
                     quality_score: float = 0.0, translator: str = "mcp_system", **kwargs) -> str:
        """Add entry to translation memory"""
        try:
            entry = TranslationMemoryEntry(
                source_text=source_text,
                target_text=target_text,
                context=context,
                quality_score=quality_score,
                translator=translator,
                **kwargs
            )
            
            self.translation_memory[entry.id] = entry
            self.stats["memory_entries"] = len(self.translation_memory)
            
            logger.debug(f"Added translation memory entry {entry.id}")
            return entry.id
            
        except Exception as e:
            logger.error(f"Failed to add translation memory entry: {e}")
            return ""
    
    async def search_memory(self, source_text: str, threshold: float = 0.8) -> List[TranslationMemoryEntry]:
        """Search translation memory for similar entries"""
        try:
            matches = []
            
            # Simple exact and partial matching (would use fuzzy matching in production)
            for entry in self.translation_memory.values():
                similarity = self._calculate_similarity(source_text, entry.source_text)
                if similarity >= threshold:
                    entry.usage_count += 1
                    entry.last_used = datetime.now()
                    matches.append(entry)
                    self.stats["memory_hits"] += 1
            
            # Sort by quality score and usage
            matches.sort(key=lambda x: (x.quality_score, x.usage_count), reverse=True)
            
            logger.debug(f"Found {len(matches)} memory matches for: {source_text[:50]}...")
            return matches
            
        except Exception as e:
            logger.error(f"Memory search failed: {e}")
            return []
    
    def _calculate_similarity(self, text1: str, text2: str) -> float:
        """Calculate text similarity (simple implementation)"""
        try:
            # Exact match
            if text1.strip() == text2.strip():
                return 1.0
            
            # Partial match
            if text1.strip() in text2.strip() or text2.strip() in text1.strip():
                return 0.85
            
            # Word overlap
            words1 = set(text1.lower().split())
            words2 = set(text2.lower().split())
            
            if not words1 or not words2:
                return 0.0
            
            overlap = len(words1.intersection(words2))
            total = len(words1.union(words2))
            
            return overlap / total if total > 0 else 0.0
            
        except Exception as e:
            logger.error(f"Similarity calculation failed: {e}")
            return 0.0
    
    async def get_glossary_suggestions(self, text: str) -> Dict[str, Any]:
        """Get glossary suggestions from the dedicated glossary service"""
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(
                    f"{self.glossary_service_url}/glossary/search",
                    params={"q": text[:100]}  # Limit search text
                )
                
                if response.status_code == 200:
                    return response.json()
                else:
                    logger.warning(f"Glossary service returned {response.status_code}")
                    return {"results": [], "total": 0}
                    
        except Exception as e:
            logger.warning(f"Could not reach glossary service: {e}")
            return {"results": [], "total": 0}
    
    async def sync_with_glossary_service(self, entry: TranslationMemoryEntry) -> bool:
        """Sync translation memory entry with glossary service"""
        try:
            glossary_data = {
                "source_text": entry.source_text,
                "target_text": entry.target_text,
                "context": entry.context,
                "quality_score": entry.quality_score,
                "translator": entry.translator,
                "approved": entry.approved,
                "tags": entry.tags
            }
            
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.post(
                    f"{self.glossary_service_url}/translation-memory/search",
                    json={"source_text": entry.source_text}
                )
                
                if response.status_code == 200:
                    logger.debug(f"Synced memory entry {entry.id} with glossary service")
                    return True
                    
        except Exception as e:
            logger.warning(f"Failed to sync with glossary service: {e}")
            
        return False
    
    def get_memory_stats(self) -> Dict[str, Any]:
        """Get translation memory statistics"""
        if not self.translation_memory:
            return {
                "total_entries": 0,
                "average_quality": 0.0,
                "approved_entries": 0,
                "contexts": {},
                "translators": {}
            }
        
        approved_count = sum(1 for entry in self.translation_memory.values() if entry.approved)
        avg_quality = sum(entry.quality_score for entry in self.translation_memory.values()) / len(self.translation_memory)
        
        contexts = {}
        translators = {}
        
        for entry in self.translation_memory.values():
            contexts[entry.context] = contexts.get(entry.context, 0) + 1
            translators[entry.translator] = translators.get(entry.translator, 0) + 1
        
        return {
            "total_entries": len(self.translation_memory),
            "average_quality": avg_quality,
            "approved_entries": approved_count,
            "approval_rate": approved_count / len(self.translation_memory) if self.translation_memory else 0,
            "contexts": contexts,
            "translators": translators,
            "memory_hits": self.stats["memory_hits"]
        }
    
    def get_translation(self, translation_id: str):
        """Get translation by ID"""
        return self.translations.get(translation_id)
    
    def get_stats(self) -> Dict[str, Any]:
        """Get comprehensive translation statistics"""
        memory_stats = self.get_memory_stats()
        
        return {
            **self.stats,
            "memory_stats": memory_stats,
            "efficiency_metrics": {
                "memory_hit_rate": self.stats["memory_hits"] / max(self.stats["total_translations"], 1),
                "avg_processing_time": self.stats["total_processing_time"] / max(self.stats["total_translations"], 1),
                "quality_trend": self.stats["average_confidence"]
            }
        }
    
    def list_translations(self):
        """List all translation IDs with enhanced metadata"""
        return {
            "translations": list(self.translations.keys()),
            "total": len(self.translations),
            "memory_entries": len(self.translation_memory),
            "recent_translations": list(self.translations.keys())[-10:] if self.translations else []
        }
    
    def get_memory_entry(self, entry_id: str) -> Optional[TranslationMemoryEntry]:
        """Get translation memory entry by ID"""
        return self.translation_memory.get(entry_id)
    
    def update_memory_entry(self, entry_id: str, **updates) -> bool:
        """Update translation memory entry"""
        try:
            entry = self.translation_memory.get(entry_id)
            if not entry:
                return False
            
            for key, value in updates.items():
                if hasattr(entry, key):
                    setattr(entry, key, value)
            
            logger.debug(f"Updated memory entry {entry_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to update memory entry {entry_id}: {e}")
            return False
    
    def approve_memory_entry(self, entry_id: str, scholar_name: str = "system") -> bool:
        """Approve translation memory entry for theological accuracy"""
        try:
            entry = self.translation_memory.get(entry_id)
            if not entry:
                return False
            
            entry.approved = True
            entry.approved_at = datetime.now()
            entry.tags.append(f"approved_by_{scholar_name}")
            
            # Update theological accuracy stats
            approved_entries = sum(1 for e in self.translation_memory.values() if e.approved)
            self.stats["theological_accuracy"] = approved_entries / len(self.translation_memory)
            
            logger.info(f"Approved memory entry {entry_id} by {scholar_name}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to approve memory entry {entry_id}: {e}")
            return False 