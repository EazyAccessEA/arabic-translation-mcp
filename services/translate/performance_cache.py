"""
Performance Cache - High-speed caching for glossary lookups and translations
Implements LRU cache with TTL for optimal translation performance
"""

import time
import logging
from typing import Dict, Any, Optional, Tuple
from collections import OrderedDict
from dataclasses import dataclass
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

@dataclass
class CacheEntry:
    """Cache entry with TTL support"""
    value: Any
    created_at: float
    access_count: int = 0
    last_accessed: float = 0

class PerformanceCache:
    """High-performance LRU cache with TTL for translation operations"""
    
    def __init__(self, max_size: int = 1000, ttl_seconds: int = 3600):
        self.max_size = max_size
        self.ttl_seconds = ttl_seconds
        self.cache: OrderedDict = OrderedDict()
        self.stats = {
            "hits": 0,
            "misses": 0,
            "evictions": 0,
            "size": 0
        }
        
    def _is_expired(self, entry: CacheEntry) -> bool:
        """Check if cache entry has expired"""
        return (time.time() - entry.created_at) > self.ttl_seconds
    
    def _evict_expired(self):
        """Remove expired entries"""
        current_time = time.time()
        expired_keys = []
        
        for key, entry in self.cache.items():
            if (current_time - entry.created_at) > self.ttl_seconds:
                expired_keys.append(key)
        
        for key in expired_keys:
            del self.cache[key]
            self.stats["evictions"] += 1
    
    def get(self, key: str) -> Optional[Any]:
        """Get value from cache with LRU and TTL support"""
        if key not in self.cache:
            self.stats["misses"] += 1
            return None
        
        entry = self.cache[key]
        
        # Check if expired
        if self._is_expired(entry):
            del self.cache[key]
            self.stats["misses"] += 1
            self.stats["evictions"] += 1
            return None
        
        # Move to end (most recently used)
        self.cache.move_to_end(key)
        entry.access_count += 1
        entry.last_accessed = time.time()
        
        self.stats["hits"] += 1
        return entry.value
    
    def put(self, key: str, value: Any):
        """Put value in cache with LRU eviction"""
        current_time = time.time()
        
        if key in self.cache:
            # Update existing entry
            self.cache[key].value = value
            self.cache[key].created_at = current_time
            self.cache.move_to_end(key)
        else:
            # Add new entry
            entry = CacheEntry(
                value=value,
                created_at=current_time,
                last_accessed=current_time
            )
            self.cache[key] = entry
            
            # Evict if over size limit
            if len(self.cache) > self.max_size:
                # Remove least recently used
                oldest_key = next(iter(self.cache))
                del self.cache[oldest_key]
                self.stats["evictions"] += 1
        
        self.stats["size"] = len(self.cache)
    
    def clear(self):
        """Clear all cache entries"""
        self.cache.clear()
        self.stats = {"hits": 0, "misses": 0, "evictions": 0, "size": 0}
    
    def get_stats(self) -> Dict[str, Any]:
        """Get cache performance statistics"""
        total_requests = self.stats["hits"] + self.stats["misses"]
        hit_rate = (self.stats["hits"] / total_requests * 100) if total_requests > 0 else 0
        
        return {
            **self.stats,
            "hit_rate_percent": round(hit_rate, 2),
            "total_requests": total_requests,
            "cache_efficiency": "excellent" if hit_rate > 80 else "good" if hit_rate > 60 else "poor"
        }
    
    def cleanup(self):
        """Clean up expired entries manually"""
        self._evict_expired()
        self.stats["size"] = len(self.cache)

class GlossaryCache:
    """Specialized cache for glossary operations with pre-computation"""
    
    def __init__(self, glossary_dict: Dict[str, str]):
        self.glossary = glossary_dict
        self.term_cache = PerformanceCache(max_size=500, ttl_seconds=7200)  # 2 hours TTL
        self.translation_cache = PerformanceCache(max_size=1000, ttl_seconds=3600)  # 1 hour TTL
        
        # Pre-compute common term patterns
        self._precompute_patterns()
    
    def _precompute_patterns(self):
        """Pre-compute regex patterns for faster matching"""
        import re
        
        # Sort terms by length (longest first) for better matching
        sorted_terms = sorted(self.glossary.keys(), key=len, reverse=True)
        
        # Cache frequently used terms
        for term in sorted_terms[:50]:  # Cache top 50 longest terms
            self.term_cache.put(f"term:{term}", self.glossary[term])
    
    def get_term_translation(self, arabic_term: str) -> Optional[str]:
        """Get translation for a specific Arabic term (cached)"""
        cache_key = f"term:{arabic_term}"
        cached = self.term_cache.get(cache_key)
        
        if cached is not None:
            return cached
        
        # Check if term exists in glossary
        if arabic_term in self.glossary:
            translation = self.glossary[arabic_term]
            self.term_cache.put(cache_key, translation)
            return translation
        
        return None
    
    def translate_text_cached(self, text: str) -> Tuple[str, list]:
        """Translate text with caching (high performance)"""
        cache_key = f"text:{hash(text)}"
        cached = self.translation_cache.get(cache_key)
        
        if cached is not None:
            return cached["translated"], cached["used_terms"]
        
        # Perform translation
        translated_text = text
        used_terms = []
        
        # Use cached term lookups
        for arabic_term in self.glossary.keys():
            if arabic_term in text:
                translation = self.get_term_translation(arabic_term)
                if translation:
                    translated_text = translated_text.replace(arabic_term, translation)
                    used_terms.append(f"{arabic_term} -> {translation}")
        
        # Cache the result
        result = {"translated": translated_text, "used_terms": used_terms}
        self.translation_cache.put(cache_key, result)
        
        return translated_text, used_terms
    
    def get_performance_stats(self) -> Dict[str, Any]:
        """Get comprehensive performance statistics"""
        return {
            "term_cache": self.term_cache.get_stats(),
            "translation_cache": self.translation_cache.get_stats(),
            "glossary_size": len(self.glossary),
            "cache_memory_efficiency": {
                "term_cache_entries": len(self.term_cache.cache),
                "translation_cache_entries": len(self.translation_cache.cache)
            }
        }
    
    def warm_cache(self, frequent_terms: list):
        """Warm up cache with frequently used terms"""
        for term in frequent_terms:
            if term in self.glossary:
                self.term_cache.put(f"term:{term}", self.glossary[term])
        
        logger.info(f"Warmed cache with {len(frequent_terms)} frequent terms")

# Global cache instances
glossary_cache: Optional[GlossaryCache] = None
performance_stats = {
    "cache_initialized": False,
    "last_cleanup": None,
    "total_speedup": 0.0
}

def initialize_glossary_cache(glossary_dict: Dict[str, str]) -> GlossaryCache:
    """Initialize global glossary cache"""
    global glossary_cache, performance_stats
    
    glossary_cache = GlossaryCache(glossary_dict)
    performance_stats["cache_initialized"] = True
    performance_stats["last_cleanup"] = datetime.now().isoformat()
    
    logger.info(f"Performance cache initialized with {len(glossary_dict)} terms")
    return glossary_cache

def get_glossary_cache() -> Optional[GlossaryCache]:
    """Get the global glossary cache instance"""
    return glossary_cache

def cleanup_caches():
    """Clean up all cache instances"""
    global performance_stats
    
    if glossary_cache:
        glossary_cache.term_cache.cleanup()
        glossary_cache.translation_cache.cleanup()
        performance_stats["last_cleanup"] = datetime.now().isoformat()
        logger.info("Performance caches cleaned up")