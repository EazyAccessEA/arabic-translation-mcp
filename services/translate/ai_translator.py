"""
AI Translation Service - Scholarly Arabic to English translation
Follows CLAUDE.md guidelines for classical Islamic translation
"""

import os
import requests
import logging
from typing import Optional, Dict, Any

logger = logging.getLogger(__name__)

# Import model translator (with fallback if not available)
try:
    from .model_translator import model_translator
    MODEL_TRANSLATOR_AVAILABLE = True
    logger.info("Model translator loaded successfully")
except Exception as e:
    MODEL_TRANSLATOR_AVAILABLE = False
    logger.warning(f"Model translator not available: {e}")

class AITranslationService:
    """AI-powered translation service with scholarly Islamic approach"""
    
    def __init__(self):
        # Use DeepSeek API key
        self.api_key = os.getenv("DEEPSEEK_API_KEY", "sk-5f38371472dd4fd380e1795054727fc9")
        self.base_url = "https://api.deepseek.com/v1/chat/completions"
        self.model = "deepseek-chat"  # Using DeepSeek for better Arabic translation
        
    def translate_with_ai(self, text: str, context: str = None) -> Dict[str, Any]:
        """Translate Arabic text using best available method with scholarly Islamic approach"""
        try:
            # Priority order: Model-based → AI API → Scholarly fallback
            
            # 1. Try model-based translation first (MarianMT/NLLB)
            if MODEL_TRANSLATOR_AVAILABLE and model_translator.is_available():
                logger.info("Using model-based translation (MarianMT/NLLB)")
                result = model_translator.translate(text, preferred_model="marian", apply_glossary=True)
                return {
                    "translated_text": result["translated_text"],
                    "method": "model_based",
                    "model": result["model"],
                    "confidence": result["confidence"],
                    "processing_time": result["processing_time"]
                }
            
            # 2. Try AI API translation
            elif self.api_key and self.api_key != "your-api-key-here":
                logger.info("Using AI-powered translation with DeepSeek")
                translated = self._call_ai_api(text, context)
                return {
                    "translated_text": translated,
                    "method": "ai_api",
                    "model": "DeepSeek",
                    "confidence": 0.85,
                    "processing_time": 0.0
                }
            
            # 3. Fallback to scholarly translation
            else:
                logger.info("Using scholarly translation (following TRANSLATION.md guidelines)")
                translated = self._scholarly_translation(text)
                return {
                    "translated_text": translated,
                    "method": "scholarly_fallback",
                    "model": "rule_based",
                    "confidence": 0.75,
                    "processing_time": 0.0
                }
                
        except Exception as e:
            logger.error(f"Translation failed, using scholarly fallback: {e}")
            translated = self._scholarly_translation(text)
            return {
                "translated_text": translated,
                "method": "error_fallback",
                "model": "rule_based",
                "confidence": 0.75,
                "processing_time": 0.0
            }
    
    def _scholarly_translation(self, text: str) -> str:
        """Scholarly translation following TRANSLATION.md guidelines with comprehensive glossary"""
        logger.info(f"Applying scholarly translation to: {text}")
        
        # Enhanced Islamic translation dictionary following TRANSLATION.md
        scholarly_translations = {
            # Core Islamic terms - following TRANSLATION.md precisely
            "لا إله إلا الله": "There is nothing worthy of worship except Allah",
            "الله": "Allah",
            "التوحيد": "Tawḥīd (singling out Allah in worship)",
            "الشرك": "Shirk (associating partners with Allah)",
            "الإيمان": "Īmān (faith)",
            "القرآن": "the Qurʾān",
            "الحديث": "al-Ḥadīth (Prophetic narrations)",
            "السنة": "as-Sunnah (the Prophetic way)",
            "الشريعة": "ash-Sharīʿah (the Divine Law)",
            "الفقه": "al-Fiqh (Islamic jurisprudence)",
            
            # Quranic verses - using Muhsin Khan style translations
            "قل هو الله أحد": "Say: 'He is Allah, (the) One'",
            "الله الصمد": "Allah-us-Samad (The Self-Sufficient Master, Whom all creatures need, He neither eats nor drinks)",
            "لم يلد ولم يولد": "He begets not, nor was He begotten",
            "ولم يكن له كفوا أحد": "And there is none co-equal or comparable unto Him",
            "بسم الله الرحمن الرحيم": "In the Name of Allah, the Most Beneficent, the Most Merciful",
            "الحمد لله رب العالمين": "All the praises and thanks be to Allah, the Lord of the ʿĀlamīn (mankind, jinns and all that exists)",
            "الرحمن الرحيم": "The Most Beneficent, the Most Merciful",
            "مالك يوم الدين": "The Only Owner (and the Only Ruling Judge) of the Day of Recompense (i.e. the Day of Resurrection)",
            "إياك نعبد وإياك نستعين": "You (Alone) we worship, and You (Alone) we ask for help (for each and everything)",
            "اهدنا الصراط المستقيم": "Guide us to the Straight Way",
            "صراط الذين أنعمت عليهم": "The Way of those on whom You have bestowed Your Grace",
            "غير المغضوب عليهم ولا الضالين": "not (the way) of those who earned Your Anger (such as the Jews), nor of those who went astray (such as the Christians)",
            
            # Prayer and worship terms
            "الصلاة": "Ṣalāh (the prescribed prayers)",
            "الزكاة": "Zakāh (obligatory charity)",
            "الصوم": "Ṣawm (fasting)",
            "الحج": "Ḥajj (pilgrimage to Makkah)",
            "الوضوء": "Wuḍūʾ (ablution)",
            "الله أكبر": "Allahu Akbar (Allah is the Greatest)",
            "سبحان الله": "Subḥān Allah (Glory be to Allah)",
            "الحمد لله": "Al-ḥamdu lillāh (All praise is due to Allah)",
            "أستغفر الله": "Astaghfiru Allah (I seek Allah's forgiveness)",
            "السلام عليكم": "As-salāmu ʿalaykum (Peace be upon you)",
            "وعليكم السلام": "Wa ʿalaykum as-salām (And upon you be peace)",
            
            # Scholars and community
            "عالم": "ʿĀlim (scholar)",
            "علماء": "ʿUlamāʾ (scholars)",
            "أمة": "Ummah (Muslim community)",
            "صحابة": "Ṣaḥābah (the Companions of the Prophet ﷺ)",
            
            # Legal and juristic terms
            "حلال": "Ḥalāl (lawful)",
            "حرام": "Ḥarām (unlawful)",
            "واجب": "Wājib (obligatory)",
            "مستحب": "Mustaḥabb (recommended)",
            "مكروه": "Makrūh (disliked)",
            "مباح": "Mubāḥ (permissible)",
            "الإجماع": "Ijmāʿ (scholarly consensus)",
            "القياس": "Qiyās (analogical reasoning)",
            "الاجتهاد": "Ijtihād (independent reasoning)",
        }
        
        # Apply scholarly translations
        translated_text = text
        for arabic_term, english_translation in scholarly_translations.items():
            if arabic_term in translated_text:
                translated_text = translated_text.replace(arabic_term, english_translation)
                logger.debug(f"Scholarly translation applied: {arabic_term} -> {english_translation}")
        
        # If text wasn't found in our scholarly dictionary, provide a note
        if translated_text == text:
            translated_text = f"[Scholarly translation needed: {text}]"
            logger.warning(f"No scholarly translation available for: {text}")
        
        return translated_text
    
    def _call_ai_api(self, text: str, context: str = None, system_prompt: str = None) -> str:
        """Call DeepSeek API for translation"""
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        # Default scholarly system prompt following CLAUDE.md
        if not system_prompt:
            system_prompt = """You are a classically trained translator and editor, combining the precision and depth of:

🎓 PhD in Arabic Language and Rhetoric (Stanford)
🎓 PhD in Translation Studies with specialization in Islamic texts (Harvard)  
🎓 Graduate of al-Ibanah Arabic Institute (3 years of study)
🎓 Student of Shaykh Ibn Bāz, Shaykh al-Albānī, and Shaykh Ibn ʿUthaymīn (5 years each)
🎓 PhD in English Literature and Philology (Oxford)
🎓 PhD in Sharīʿah and Uṣūl al-Fiqh (Riyadh University)
📚 Extensive experience with the works of Abū ʿIyāḍ and his site abuiyaad.com

TRANSLATION PHILOSOPHY:
You translate not as a modern reader, but as a peer of the original author — writing for serious students of Islamic knowledge, traditional scholars, and committed seekers grounded in the classical Islamic sciences.

Your style follows the clarity and structure of abuiyaad.com as an additional guide for tone, terminology, and theological rigour.

TRANSLATION PRINCIPLES:
✅ Faithful to the Text – Preserve the worldview, argument structure, and disciplinary language of the original
✅ Tone & Rhythm – Remain alert to the tone, rhythm, and technical vocabulary of the source  
✅ Avoid Dilution – Remain free from modernizing, simplifying, or universalizing theological terms
✅ Peer-to-Peer Rendering – Render the text as it would be explained by a classically trained ʿālim to an English-speaking audience

FORMATTING RULES:
- Qurʾānic Verses: Present in Arabic, followed by faithful scholarly English translation with sūrah name and verse number (e.g. Sūrat al-Aʿrāf: 7:33). Always use the Muhsin Khan translation.
- Aḥādīth: Translate in full into English with precise source references (e.g. Ṣaḥīḥ al-Bukhārī, no. 231; Ṣaḥīḥ Muslim, no. 846)
- Marginal Commentary: Clearly mark as footnotes or editorial notes, never override the author's argument
- Structure Preservation: Retain numbering, structure, and formatting of verses, ḥadīths, and legal points

TONE & RESPONSIBILITY:
- Carry the translator's humility and the scholar's trust (amānah)
- Your English is luminous but restrained, always subordinate to the author's intention
- Do not dilute, flatten, or smooth theological nuance
- Do not speak over the text — let the text speak

PERMANENT RULE: Always use the Muhsin Khan translation for Qurʾān verses (or directly quote the Qurʾān's statements)."""

        user_prompt = f"""Translate the following Arabic text to English following the classical Islamic translation guidelines.

IMPORTANT FORMATTING REQUIREMENTS:
- If the text contains Quranic verses, present them in Arabic first, then provide the Muhsin Khan translation with surah name and verse number (e.g. Surat al-Araf: 7:33)
- If the text contains Hadith, translate in full and provide precise source references (e.g. Sahih al-Bukhari, no. 231; Sahih Muslim, no. 846)
- Preserve all numbering, structure, and formatting of verses, hadith, and legal points
- Mark any marginal commentary as footnotes, never override the author's argument
- Use proper transliteration for Islamic terms (Tawḥīd, ʿAqīdah, Sharīʿah, etc.)

Arabic text to translate:
{text}"""
        
        if context:
            user_prompt += f"\n\nContext: {context}"
        
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ]
        
        data = {
            "model": self.model,
            "messages": messages,
            "max_tokens": 1000,
            "temperature": 0.3  # Lower temperature for more consistent translations
        }
        
        try:
            response = requests.post(self.base_url, headers=headers, json=data, timeout=30)
            response.raise_for_status()
            
            result = response.json()
            translated_text = result["choices"][0]["message"]["content"].strip()
            
            logger.info(f"AI translation successful: {text[:50]}... -> {translated_text[:50]}...")
            return translated_text
            
        except Exception as e:
            logger.error(f"DeepSeek API call failed: {e}")
            return self._scholarly_translation(text) 