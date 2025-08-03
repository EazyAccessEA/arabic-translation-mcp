"""
MarianMT/NLLB Model Translation Service
Implements fine-tuned models for Arabic→English with Islamic context awareness
"""

import torch
from transformers import (
    MarianMTModel, MarianTokenizer,
    NllbTokenizer, M2M100ForConditionalGeneration
)
import logging
from typing import Optional, List, Dict, Any
import os
from datetime import datetime

logger = logging.getLogger(__name__)

class ModelTranslationService:
    """Local model-based translation using MarianMT and NLLB"""
    
    def __init__(self):
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.models = {}
        self.tokenizers = {}
        
        # Model configurations
        self.model_configs = {
            "marian_ar_en": {
                "model_name": "Helsinki-NLP/opus-mt-ar-en",
                "description": "MarianMT Arabic to English",
                "type": "marian"
            },
            "nllb_ar_en": {
                "model_name": "facebook/nllb-200-distilled-600M",
                "description": "NLLB Arabic to English (600M)",
                "type": "nllb"
            }
        }
        
        self.initialize_models()
    
    def initialize_models(self):
        """Initialize translation models"""
        logger.info("Initializing translation models...")
        
        try:
            # Initialize MarianMT model
            self._load_marian_model()
            
            # Initialize NLLB model (optional - larger download)
            if os.getenv("ENABLE_NLLB", "false").lower() == "true":
                self._load_nllb_model()
            else:
                logger.info("NLLB model disabled. Set ENABLE_NLLB=true to enable.")
                
        except Exception as e:
            logger.warning(f"Could not load all models: {e}")
            logger.info("Translation service will fall back to AI/scholarly translation")
    
    def _load_marian_model(self):
        """Load MarianMT Arabic-English model"""
        try:
            model_name = self.model_configs["marian_ar_en"]["model_name"]
            logger.info(f"Loading MarianMT model: {model_name}")
            
            self.tokenizers["marian"] = MarianTokenizer.from_pretrained(model_name)
            self.models["marian"] = MarianMTModel.from_pretrained(model_name).to(self.device)
            
            logger.info("✅ MarianMT model loaded successfully")
            
        except Exception as e:
            logger.error(f"Failed to load MarianMT model: {e}")
            raise
    
    def _load_nllb_model(self):
        """Load NLLB model for Arabic-English translation"""
        try:
            model_name = self.model_configs["nllb_ar_en"]["model_name"]
            logger.info(f"Loading NLLB model: {model_name}")
            
            self.tokenizers["nllb"] = NllbTokenizer.from_pretrained(model_name)
            self.models["nllb"] = M2M100ForConditionalGeneration.from_pretrained(model_name).to(self.device)
            
            logger.info("✅ NLLB model loaded successfully")
            
        except Exception as e:
            logger.error(f"Failed to load NLLB model: {e}")
            raise
    
    def translate_with_marian(self, text: str, apply_glossary: bool = True) -> Dict[str, Any]:
        """Translate using MarianMT model"""
        if "marian" not in self.models:
            raise ValueError("MarianMT model not available")
        
        try:
            start_time = datetime.now()
            
            # Tokenize input
            inputs = self.tokenizers["marian"](
                text, 
                return_tensors="pt", 
                padding=True, 
                truncation=True,
                max_length=512
            ).to(self.device)
            
            # Generate translation
            with torch.no_grad():
                outputs = self.models["marian"].generate(
                    **inputs,
                    max_length=512,
                    num_beams=4,
                    length_penalty=0.6,
                    early_stopping=True
                )
            
            # Decode translation
            translated = self.tokenizers["marian"].decode(
                outputs[0], 
                skip_special_tokens=True
            )
            
            processing_time = (datetime.now() - start_time).total_seconds()
            
            # Apply Islamic glossary post-processing if requested
            if apply_glossary:
                translated = self._apply_islamic_glossary(translated)
            
            return {
                "translated_text": translated,
                "model": "MarianMT (Helsinki-NLP/opus-mt-ar-en)",
                "processing_time": processing_time,
                "confidence": 0.8,  # MarianMT doesn't provide confidence scores
                "method": "model_based"
            }
            
        except Exception as e:
            logger.error(f"MarianMT translation failed: {e}")
            raise
    
    def translate_with_nllb(self, text: str, apply_glossary: bool = True) -> Dict[str, Any]:
        """Translate using NLLB model"""
        if "nllb" not in self.models:
            raise ValueError("NLLB model not available")
        
        try:
            start_time = datetime.now()
            
            # Set source and target languages
            self.tokenizers["nllb"].src_lang = "arb_Arab"  # Arabic
            
            # Tokenize input
            inputs = self.tokenizers["nllb"](
                text,
                return_tensors="pt",
                padding=True,
                truncation=True,
                max_length=512
            ).to(self.device)
            
            # Generate translation to English
            with torch.no_grad():
                outputs = self.models["nllb"].generate(
                    **inputs,
                    forced_bos_token_id=self.tokenizers["nllb"].lang_code_to_id["eng_Latn"],
                    max_length=512,
                    num_beams=4,
                    length_penalty=0.6,
                    early_stopping=True
                )
            
            # Decode translation
            translated = self.tokenizers["nllb"].decode(
                outputs[0],
                skip_special_tokens=True
            )
            
            processing_time = (datetime.now() - start_time).total_seconds()
            
            # Apply Islamic glossary post-processing if requested
            if apply_glossary:
                translated = self._apply_islamic_glossary(translated)
            
            return {
                "translated_text": translated,
                "model": "NLLB (facebook/nllb-200-distilled-600M)",
                "processing_time": processing_time,
                "confidence": 0.85,  # NLLB generally higher quality
                "method": "model_based"
            }
            
        except Exception as e:
            logger.error(f"NLLB translation failed: {e}")
            raise
    
    def translate(self, text: str, preferred_model: str = "marian", apply_glossary: bool = True) -> Dict[str, Any]:
        """Main translation method with model selection"""
        if not text or not text.strip():
            return {
                "translated_text": "",
                "model": "none",
                "processing_time": 0.0,
                "confidence": 0.0,
                "method": "empty_input"
            }
        
        try:
            if preferred_model == "nllb" and "nllb" in self.models:
                return self.translate_with_nllb(text, apply_glossary)
            elif preferred_model == "marian" and "marian" in self.models:
                return self.translate_with_marian(text, apply_glossary)
            else:
                # Fallback to available model
                if "marian" in self.models:
                    logger.info("Falling back to MarianMT model")
                    return self.translate_with_marian(text, apply_glossary)
                elif "nllb" in self.models:
                    logger.info("Falling back to NLLB model")
                    return self.translate_with_nllb(text, apply_glossary)
                else:
                    raise ValueError("No translation models available")
                    
        except Exception as e:
            logger.error(f"Model translation failed: {e}")
            raise
    
    def _apply_islamic_glossary(self, text: str) -> str:
        """Apply Islamic terminology corrections to model output"""
        # Key Islamic terms that models often mistranslate
        corrections = {
            # Common model mistakes → Scholarly corrections
            "God": "Allah",
            "god": "Allah", 
            "the Almighty": "Allah",
            "the Lord": "Allah",
            "Quran": "Qurʾān",
            "Koran": "Qurʾān",
            "Prophet Muhammad": "the Prophet ﷺ",
            "Muhammad": "the Prophet ﷺ",
            "Islamic law": "Sharīʿah",
            "Islamic jurisprudence": "Fiqh",
            "faith": "Īmān",
            "belief": "Īmān",
            "worship": "ʿIbādah",
            "prayer": "Ṣalāh",
            "pilgrimage": "Ḥajj",
            "charity": "Zakāh",
            "fasting": "Ṣawm",
            "unity of God": "Tawḥīd",
            "associating partners": "Shirk"
        }
        
        corrected_text = text
        for incorrect, correct in corrections.items():
            # Case-sensitive replacement to maintain proper capitalization
            corrected_text = corrected_text.replace(incorrect, correct)
        
        return corrected_text
    
    def get_model_info(self) -> Dict[str, Any]:
        """Get information about loaded models"""
        return {
            "available_models": list(self.models.keys()),
            "model_configs": self.model_configs,
            "device": str(self.device),
            "total_models": len(self.models)
        }
    
    def is_available(self) -> bool:
        """Check if any models are available"""
        return len(self.models) > 0

# Global model translator instance
model_translator = ModelTranslationService()