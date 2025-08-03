"""
Context Processor - Enhanced MCP context packet processing with translation memory
Follows CLAUDE.md guidelines for clean code organization
"""

import logging
import time
import re
import httpx
from typing import Dict, Any, Optional
from mcp_core.schemas.context_packet import ProcessingResult

logger = logging.getLogger(__name__)

class ContextProcessor:
    """Enhanced context processor with translation memory and glossary integration"""
    
    def __init__(self, ai_translator, glossary, translation_db):
        self.ai_translator = ai_translator
        self.glossary = glossary
        self.translation_db = translation_db
        self.glossary_service_url = "http://localhost:8007"
    
    def extract_text_from_context(self, context_data: Dict[str, Any]) -> tuple[Optional[str], Dict[str, Any]]:
        """Extract text from various possible sources in the context"""
        text_to_translate = None
        source_info = {}
        
        # Check for direct text data
        if context_data.get("text"):
            text_to_translate = context_data.get("text")
            source_info["source"] = "direct_text"
        
        # Check for extracted text from ingestion
        elif context_data.get("file_info", {}).get("extracted_text"):
            text_to_translate = context_data.get("file_info", {}).get("extracted_text")
            source_info["source"] = "ingestion_extracted_text"
            source_info["file_info"] = context_data.get("file_info")
        
        # Check for OCR results
        elif context_data.get("ocr_result", {}).get("cleaned_text"):
            text_to_translate = context_data.get("ocr_result", {}).get("cleaned_text")
            source_info["source"] = "ocr_cleaned_text"
            source_info["ocr_info"] = context_data.get("ocr_result")
        
        # Check for extracted_text from other services
        elif context_data.get("extracted_text"):
            text_to_translate = context_data.get("extracted_text")
            source_info["source"] = "extracted_text"
        
        return text_to_translate, source_info
    
    def detect_language(self, text: str) -> Dict[str, int]:
        """Detect language composition of text"""
        arabic_chars = len(re.findall(r'[\u0600-\u06FF]', text))
        english_chars = len(re.findall(r'[a-zA-Z]', text))
        
        return {
            "arabic_chars": arabic_chars,
            "english_chars": english_chars,
            "needs_translation": arabic_chars > 0
        }
    
    async def process_context(self, context, start_time: float) -> ProcessingResult:
        """Process a context packet from MCP Core"""
        try:
            logger.info(f"Processing translation context {context.id} from MCP Core")
            
            # Extract text from context
            text_to_translate, source_info = self.extract_text_from_context(context.data)
            
            if not text_to_translate:
                logger.error("No text data found in context")
                return ProcessingResult(
                    success=False,
                    message="No text data found in context",
                    error="Context must contain 'text', 'file_info.extracted_text', 'ocr_result.cleaned_text', or 'extracted_text'",
                    processing_time=time.time() - start_time
                )
            
            if not text_to_translate.strip():
                logger.warning("Empty text provided for translation")
                return ProcessingResult(
                    success=True,
                    message="Empty text provided - no translation needed",
                    data={
                        "original_context_id": context.id,
                        "translation_id": f"empty_{int(start_time)}",
                        "original_text": "",
                        "translated_text": "",
                        "source_info": source_info
                    },
                    processing_time=time.time() - start_time
                )
            
            logger.info(f"Found text to translate: {len(text_to_translate)} characters from {source_info['source']}")
            
            # Detect language
            language_info = self.detect_language(text_to_translate)
            
            if not language_info["needs_translation"]:
                logger.info("No Arabic text detected - skipping translation")
                return ProcessingResult(
                    success=True,
                    message="No Arabic text detected - translation not needed",
                    data={
                        "original_context_id": context.id,
                        "translation_id": f"noarabic_{int(start_time)}",
                        "original_text": text_to_translate,
                        "translated_text": text_to_translate,  # Return as-is
                        "source_info": source_info,
                        "language_info": language_info
                    },
                    processing_time=time.time() - start_time
                )
            
            # Perform enhanced translation with memory and glossary integration
            logger.info(f"Starting enhanced translation of {language_info['arabic_chars']} Arabic characters")
            
            try:
                # Step 1: Check translation memory first (for exact matches)
                memory_matches = await self.translation_db.search_memory(text_to_translate, threshold=0.95)
                memory_used = False
                memory_info = {}
                
                if memory_matches:
                    best_match = memory_matches[0]
                    if best_match.quality_score >= 0.8 and best_match.approved:
                        # Use approved memory translation
                        translated_text = best_match.target_text
                        memory_used = True
                        memory_info = {
                            "memory_entry_id": best_match.id,
                            "memory_quality": best_match.quality_score,
                            "memory_usage_count": best_match.usage_count
                        }
                        logger.info(f"Using approved translation from memory (quality: {best_match.quality_score})")
                
                if not memory_used:
                    # Step 2: CHECK GLOSSARY FIRST - Our primary translation source
                    glossary_result = await self.apply_enhanced_glossary_first(text_to_translate)
                    
                    if glossary_result.get("glossary_coverage", 0) >= 0.7:
                        # Glossary covers most of the text - use glossary translation
                        translated_text = glossary_result["glossary_translation"]
                        logger.info(f"Using glossary-based translation (coverage: {glossary_result['glossary_coverage']:.1%})")
                    else:
                        # Step 3: Fallback to AI translation for unknown terms
                        logger.info(f"Glossary coverage low ({glossary_result.get('glossary_coverage', 0):.1%}), using AI translation")
                        translation_result = self.ai_translator.translate_with_ai(
                            text_to_translate, 
                            f"MCP Context from {source_info['source']}"
                        )
                        # Extract the actual translated text
                        if isinstance(translation_result, dict):
                            translated_text = translation_result.get("translated_text", text_to_translate)
                        else:
                            translated_text = str(translation_result)
                        
                        # Step 4: Apply glossary enforcement to AI translation
                        enforcement_result = await self.apply_enhanced_glossary(text_to_translate, translated_text)
                        if enforcement_result.get("improvements_made", False):
                            translated_text = enforcement_result["enforced_text"]
                            logger.info(f"Enhanced AI translation with {enforcement_result['terms_applied']} glossary terms")
                
                # Step 5: Apply local glossary as final pass
                glossary_translated, used_terms = self.glossary.translate_with_glossary(translated_text)
                if used_terms:
                    translated_text = glossary_translated
                    logger.info(f"Applied {len(used_terms)} additional local glossary terms")
                
                processing_time_translation = time.time() - start_time
                
                # Step 5: Calculate comprehensive quality score
                quality_score = self.calculate_translation_quality(
                    text_to_translate, translated_text, glossary_result, memory_used
                )
                
                # Create enhanced translation result
                translation_id = f"trans_{context.id}_{int(start_time)}"
                result = {
                    "original_text": text_to_translate,
                    "translated_text": translated_text,
                    "glossary_terms_used": used_terms + glossary_result.get("terms_applied", 0),
                    "confidence": quality_score,
                    "processing_time": processing_time_translation,
                    "memory_used": memory_used,
                    "memory_info": memory_info,
                    "glossary_enforcement": glossary_result,
                    "theological_compliance": glossary_result.get("theological_compliance", False)
                }
                
                # Save to database (which will also add to memory if quality is sufficient)
                self.translation_db.add_translation(translation_id, result)
                
                total_processing_time = time.time() - start_time
                
                logger.info(f"Successfully completed translation in {total_processing_time:.2f}s")
                logger.info(f"Translated {len(text_to_translate)} -> {len(translated_text)} characters")
                
                # Prepare result data
                result_data = {
                    "translation_id": translation_id,
                    "original_context_id": context.id,
                    "original_text": text_to_translate,
                    "translated_text": translated_text,
                    "source_info": source_info,
                    "translation_details": {
                        "original_length": len(text_to_translate),
                        "translated_length": len(translated_text),
                        "glossary_terms_used": len(used_terms),
                        "confidence": result["confidence"],
                        "processing_time": processing_time_translation
                    },
                    "language_info": language_info,
                    "next_service": "layout"
                }
                
                return ProcessingResult(
                    success=True,
                    message="Translation completed successfully via MCP context",
                    data=result_data,
                    processing_time=total_processing_time
                )
                
            except Exception as e:
                logger.error(f"Translation processing failed: {str(e)}")
                return ProcessingResult(
                    success=False,
                    message="Translation processing failed",
                    error=str(e),
                    processing_time=time.time() - start_time
                )
            
        except Exception as e:
            logger.error(f"Error processing translation context {context.id}: {str(e)}")
            return ProcessingResult(
                success=False,
                message="Context processing failed",
                error=str(e),
                processing_time=time.time() - start_time
            )
    
    async def apply_enhanced_glossary_first(self, arabic_text: str) -> Dict[str, Any]:
        """Apply glossary as PRIMARY translation method - check coverage first"""
        try:
            # Get glossary suggestions from the dedicated service
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.post(
                    f"{self.glossary_service_url}/process",
                    json={
                        "id": f"glossary_primary_{int(time.time())}",
                        "service": "translation",
                        "status": "processing",
                        "data": {
                            "text": arabic_text,
                            "context": "primary_glossary_translation"
                        },
                        "timestamp": time.time()
                    }
                )
                
                if response.status_code == 200:
                    result = response.json()
                    if result.get("success") and result.get("data", {}).get("text_analysis"):
                        analysis = result["data"]["text_analysis"]
                        found_terms = analysis.get("found_terms", [])
                        coverage = analysis.get("glossary_coverage", 0)
                        
                        # Build translation from found glossary terms
                        glossary_translation = arabic_text
                        for term_info in found_terms:
                            arabic_term = term_info["arabic"]
                            english_term = term_info["translation"]
                            glossary_translation = glossary_translation.replace(arabic_term, english_term)
                        
                        return {
                            "glossary_translation": glossary_translation,
                            "glossary_coverage": coverage / 100.0 if coverage > 1 else coverage,
                            "found_terms": found_terms,
                            "total_terms_found": len(found_terms)
                        }
                        
        except Exception as e:
            logger.warning(f"Primary glossary check failed: {e}")
            
        # Fallback to local glossary check
        return await self._local_glossary_coverage_check(arabic_text)
    
    async def _local_glossary_coverage_check(self, arabic_text: str) -> Dict[str, Any]:
        """Check coverage using local glossary as fallback"""
        try:
            words = arabic_text.split()
            total_words = len(words)
            found_terms = []
            glossary_translation = arabic_text
            
            # Check against local glossary
            if hasattr(self.glossary, 'glossary'):
                for arabic_term, translation_info in self.glossary.glossary.items():
                    if arabic_term in arabic_text:
                        found_terms.append({
                            "arabic": arabic_term,
                            "translation": translation_info,
                            "category": "local_glossary"
                        })
                        # Simple replacement
                        glossary_translation = glossary_translation.replace(arabic_term, translation_info)
            
            coverage = len(found_terms) / max(total_words, 1)
            
            return {
                "glossary_translation": glossary_translation,
                "glossary_coverage": coverage,
                "found_terms": found_terms,
                "total_terms_found": len(found_terms)
            }
            
        except Exception as e:
            logger.error(f"Local glossary coverage check failed: {e}")
            return {
                "glossary_translation": arabic_text,
                "glossary_coverage": 0.0,
                "found_terms": [],
                "total_terms_found": 0
            }

    async def apply_enhanced_glossary(self, original_text: str, translated_text: str) -> Dict[str, Any]:
        """Apply enhanced glossary enforcement via dedicated glossary service"""
        try:
            # Create context packet for glossary service
            context_data = {
                "translation_result": {
                    "original_text": original_text,
                    "translated_text": translated_text
                },
                "context": "translation_enforcement"
            }
            
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.post(
                    f"{self.glossary_service_url}/process",
                    json={
                        "id": f"glossary_check_{int(time.time())}",
                        "service": "translation",
                        "status": "processing",
                        "data": context_data,
                        "timestamp": time.time()
                    }
                )
                
                if response.status_code == 200:
                    result = response.json()
                    if result.get("success") and result.get("data", {}).get("glossary_enforcement"):
                        return result["data"]["glossary_enforcement"]
                        
        except Exception as e:
            logger.warning(f"Enhanced glossary application failed: {e}")
            
        # Return minimal result if service fails
        return {
            "original_text": original_text,
            "enforced_text": translated_text,
            "terms_applied": 0,
            "quality_score": 0.8,
            "theological_compliance": False,
            "improvements_made": False
        }
    
    def calculate_translation_quality(self, original_text: str, translated_text: str, 
                                    glossary_result: Dict[str, Any], memory_used: bool) -> float:
        """Calculate comprehensive translation quality score"""
        try:
            base_score = 0.7
            
            # Memory usage bonus
            if memory_used:
                base_score += 0.1
            
            # Glossary enforcement bonus
            glossary_score = glossary_result.get("quality_score", 0.8)
            theological_compliance = glossary_result.get("theological_compliance", False)
            
            if theological_compliance:
                base_score += 0.15
            elif glossary_score >= 0.9:
                base_score += 0.1
            elif glossary_score >= 0.8:
                base_score += 0.05
            
            # Length consistency check
            length_ratio = len(translated_text) / max(len(original_text), 1)
            if 0.8 <= length_ratio <= 2.0:  # Reasonable translation length
                base_score += 0.05
            
            return min(base_score, 1.0)
            
        except Exception as e:
            logger.warning(f"Quality calculation failed: {e}")
            return 0.75 