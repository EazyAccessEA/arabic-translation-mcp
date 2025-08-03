"""
Glossary Manager - Handles Islamic glossary loading and management
Follows CLAUDE.md guidelines for scholarly translation
"""

import json
import logging
from datetime import datetime
from typing import Dict, List, Optional, Any
import re
from .performance_cache import initialize_glossary_cache, get_glossary_cache

logger = logging.getLogger(__name__)

def load_enhanced_glossary():
    """Load the enhanced Islamic glossary from GLOSSARY.md"""
    try:
        glossary_path = "/Users/abuaa/Desktop/arabic-translation-mcp/GLOSSARY.md"
        with open(glossary_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Extract the dictionary from the Python syntax in the markdown
        start_marker = "ISLAMIC_GLOSSARY = {"
        end_marker = "\n}"
        
        start_idx = content.find(start_marker)
        if start_idx == -1:
            logger.warning("Could not find ISLAMIC_GLOSSARY in GLOSSARY.md")
            return {}
        
        end_idx = content.find(end_marker, start_idx) + len(end_marker)
        dict_content = content[start_idx:end_idx]
        
        # Remove comments and contentReference annotations
        lines = dict_content.split('\n')
        cleaned_lines = []
        
        for line in lines:
            # Remove comments that start with #
            if '#' in line and not line.strip().startswith('"'):
                line = line.split('#')[0].rstrip()
            
            # Remove contentReference annotations
            line = re.sub(r' :contentReference\[oaicite:\d+\]\{index=\d+\}', '', line)
            
            if line.strip():
                cleaned_lines.append(line)
        
        cleaned_content = '\n'.join(cleaned_lines)
        
        # Extract just the dictionary part
        dict_start = cleaned_content.find('{')
        dict_end = cleaned_content.rfind('}') + 1
        dict_str = cleaned_content[dict_start:dict_end]
        
        # Parse the dictionary
        dict_str = dict_str.replace("'", '"')
        
        # Handle the special case where we have a dictionary definition
        glossary_dict = {}
        for line in dict_str.split('\n'):
            line = line.strip()
            if line and ':' in line and not line.startswith('_comment'):
                # Parse the line: "arabic": "english translation"
                try:
                    parts = line.split(':', 1)
                    if len(parts) == 2:
                        arabic = parts[0].strip().strip('"').strip(',')
                        english = parts[1].strip().strip('"').strip(',')
                        if arabic and english:
                            glossary_dict[arabic] = english
                except:
                    continue
        
        logger.info(f"Loaded enhanced glossary with {len(glossary_dict)} terms from GLOSSARY.md")
        return glossary_dict
        
    except Exception as e:
        logger.error(f"Failed to load enhanced glossary: {e}")
        return {}

class IslamicGlossary:
    """Manages Islamic glossary with scholarly precision"""
    
    def __init__(self):
        self.glossary = {}
        self.term_usage_stats = {}  # Track which terms are used and how often
        self.cache = None  # Will be initialized after glossary is loaded
        self.load_glossary()
        
        # Initialize performance cache after glossary is loaded
        if self.glossary:
            self.cache = initialize_glossary_cache(self.glossary)
            
            # Warm cache with most common Islamic terms
            frequent_terms = ["الله", "القرآن", "الإسلام", "المسلم", "التوحيد", "الصلاة", "الزكاة", "الحج", "الصيام"]
            self.cache.warm_cache(frequent_terms)
            logger.info("🚀 Performance cache initialized and warmed up")
    
    def load_glossary(self):
        """Load enhanced Islamic glossary from multiple sources"""
        self.glossary = {}
        
        # First, try to load the comprehensive 150-term glossary
        glossary_150_path = "glossary_150.json"
        try:
            with open(glossary_150_path, 'r', encoding='utf-8') as f:
                glossary_150 = json.load(f)
                # Convert array format to dictionary with enhanced formatting
                for item in glossary_150:
                    arabic = item.get('arabic', '')
                    translation = item.get('translation', '')
                    category = item.get('category', '')
                    if arabic and translation:
                        # Enhanced format with category and proper transliteration
                        self.glossary[arabic] = f"{translation} [{category}]"
                logger.info(f"✅ Loaded {len(glossary_150)} terms from comprehensive glossary_150.json")
        except FileNotFoundError:
            logger.warning(f"Comprehensive glossary not found at {glossary_150_path}")
        except Exception as e:
            logger.error(f"Error loading comprehensive glossary: {e}")
        
        # Second, try to load the enhanced glossary from GLOSSARY.md
        try:
            enhanced_glossary = load_enhanced_glossary()
            if enhanced_glossary:
                # Merge enhanced glossary, but don't override comprehensive ones
                for arabic, translation in enhanced_glossary.items():
                    if arabic not in self.glossary:
                        self.glossary[arabic] = translation
                logger.info(f"✅ Merged {len(enhanced_glossary)} terms from GLOSSARY.md")
        except Exception as e:
            logger.warning(f"Failed to load enhanced glossary from GLOSSARY.md: {e}")
        
        # Third, load the simple glossary.json as final fallback
        try:
            with open("glossary.json", 'r', encoding='utf-8') as f:
                simple_glossary = json.load(f)
                # Merge simple glossary, but don't override comprehensive/enhanced ones
                for arabic, translation in simple_glossary.items():
                    if arabic not in self.glossary:
                        self.glossary[arabic] = translation
                logger.info(f"✅ Merged {len(simple_glossary)} terms from simple glossary.json")
        except FileNotFoundError:
            logger.warning("Simple glossary.json not found")
        except Exception as e:
            logger.error(f"Error loading simple glossary: {e}")
        
        # If still no glossary loaded, create a minimal basic one
        if not self.glossary:
            logger.warning("No glossary files found, creating minimal basic glossary")
            self.glossary = {
                "الله": "Allah — The one true God, worthy of all worship [Qurʾānic Terms]",
                "القرآن": "al-Qurʾān — The final revelation from Allah to Prophet Muhammad ﷺ [Qurʾānic Terms]",
                "الإسلام": "al-Islām — Submission to Allah with tawḥīd [ʿAqīdah]",
                "المسلم": "al-Muslim — One who submits to Allah [ʿAqīdah]",
                "التوحيد": "Tawḥīd — Singling out Allah in worship, Lordship, and Names and Attributes [ʿAqīdah]",
                "الصلاة": "Ṣalāh — The ritual prayer performed five times daily [Fiqh]"
            }
        
        logger.info(f"🎯 Final glossary loaded with {len(self.glossary)} terms total")
        
        # Log a sample of loaded terms for verification
        sample_terms = list(self.glossary.items())[:5]
        for arabic, english in sample_terms:
            logger.debug(f"Sample term: {arabic} -> {english}")
            
        return self.glossary
    
    def track_term_usage(self, arabic_term: str, english_translation: str):
        """Track usage of a glossary term"""
        if arabic_term not in self.term_usage_stats:
            self.term_usage_stats[arabic_term] = {
                "count": 0,
                "english": english_translation,
                "last_used": None
            }
        
        self.term_usage_stats[arabic_term]["count"] += 1
        self.term_usage_stats[arabic_term]["last_used"] = datetime.now().isoformat()
        
        logger.debug(f"Term usage tracked: {arabic_term} -> {english_translation} (count: {self.term_usage_stats[arabic_term]['count']})")
    
    def get_usage_stats(self):
        """Get term usage statistics"""
        total_terms = len(self.glossary)
        used_terms = len(self.term_usage_stats)
        most_used = None
        
        if self.term_usage_stats:
            most_used = max(self.term_usage_stats.items(), key=lambda x: x[1]["count"])
        
        return {
            "total_terms_in_glossary": total_terms,
            "terms_used": used_terms,
            "usage_percentage": round((used_terms / total_terms * 100), 2) if total_terms > 0 else 0,
            "most_used_term": {
                "arabic": most_used[0],
                "english": most_used[1]["english"],
                "count": most_used[1]["count"]
            } if most_used else None,
            "term_usage_details": self.term_usage_stats
        }
    
    def translate_with_glossary(self, text: str) -> tuple[str, List[str]]:
        """Translate text while preserving Islamic terms and tracking usage (cached)"""
        import time
        start_time = time.time()
        
        # Use high-performance cache if available
        if self.cache:
            translated_text, used_terms = self.cache.translate_text_cached(text)
            
            # Track usage for found terms
            for used_term in used_terms:
                if " -> " in used_term:
                    arabic_term, english_term = used_term.split(" -> ", 1)
                    self.track_term_usage(arabic_term, english_term)
            
            processing_time = time.time() - start_time
            if processing_time < 0.001:  # Sub-millisecond = cache hit
                logger.debug(f"⚡ Cache hit: {len(used_terms)} terms, {processing_time:.6f}s")
            
            return translated_text, used_terms
        
        # Fallback to original method if cache unavailable
        translated_text = text
        used_terms = []
        
        # Replace Islamic terms with their English equivalents and track usage
        for arabic_term, english_term in self.glossary.items():
            if arabic_term in text:
                translated_text = translated_text.replace(arabic_term, english_term)
                used_terms.append(f"{arabic_term} -> {english_term}")
                
                # Track term usage
                self.track_term_usage(arabic_term, english_term)
        
        processing_time = time.time() - start_time
        logger.debug(f"🐌 No cache: {len(used_terms)} terms, {processing_time:.4f}s")
        
        return translated_text, used_terms
    
    def get_cache_stats(self) -> Dict[str, Any]:
        """Get performance cache statistics"""
        if self.cache:
            return self.cache.get_performance_stats()
        return {"cache_enabled": False} 