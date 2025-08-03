"""
Automated Glossary Learning System
Continuously discovers new Arabic terms to add to our glossary
"""

import re
import json
import logging
from typing import Dict, List, Set, Any
from datetime import datetime
from collections import Counter, defaultdict

logger = logging.getLogger(__name__)

class GlossaryLearningSystem:
    """Automatically discovers and suggests new Arabic terms for the glossary"""
    
    def __init__(self):
        self.discovered_terms: Dict[str, Dict[str, Any]] = {}
        self.term_frequency = Counter()
        self.context_patterns = defaultdict(list)
        self.scholar_feedback = {}
        
    def extract_arabic_terms(self, text: str) -> List[str]:
        """Extract Arabic terms from text"""
        # Arabic Unicode range: \u0600-\u06FF
        arabic_pattern = r'[\u0600-\u06FF]+(?:\s+[\u0600-\u06FF]+)*'
        terms = re.findall(arabic_pattern, text)
        
        # Filter out single characters and common particles
        filtered_terms = []
        stop_words = {'في', 'من', 'إلى', 'على', 'مع', 'هذا', 'هذه', 'ذلك', 'التي', 'الذي'}
        
        for term in terms:
            term = term.strip()
            if len(term) > 2 and term not in stop_words:
                filtered_terms.append(term)
        
        return filtered_terms
    
    def analyze_translation_request(self, original_text: str, translated_text: str, 
                                  method: str, confidence: float):
        """Analyze translation to discover new terms"""
        try:
            # Extract Arabic terms from original text
            arabic_terms = self.extract_arabic_terms(original_text)
            
            for term in arabic_terms:
                # Update frequency count
                self.term_frequency[term] += 1
                
                # If this was an AI translation (not glossary), it's a learning opportunity
                if method in ['ai_api', 'ai_with_glossary_fallback'] and confidence >= 0.8:
                    if term not in self.discovered_terms:
                        self.discovered_terms[term] = {
                            'first_seen': datetime.now().isoformat(),
                            'frequency': 1,
                            'contexts': [original_text[:100] + '...' if len(original_text) > 100 else original_text],
                            'ai_translations': [translated_text[:200] + '...' if len(translated_text) > 200 else translated_text],
                            'confidence_scores': [confidence],
                            'suggested_category': self._suggest_category(term, original_text),
                            'priority_score': 1
                        }
                    else:
                        # Update existing entry
                        entry = self.discovered_terms[term]
                        entry['frequency'] += 1
                        entry['contexts'].append(original_text[:100] + '...' if len(original_text) > 100 else original_text)
                        entry['ai_translations'].append(translated_text[:200] + '...' if len(translated_text) > 200 else translated_text)
                        entry['confidence_scores'].append(confidence)
                        entry['priority_score'] = self._calculate_priority(entry)
                        
                        # Keep only last 5 contexts to avoid bloat
                        if len(entry['contexts']) > 5:
                            entry['contexts'] = entry['contexts'][-5:]
                        if len(entry['ai_translations']) > 5:
                            entry['ai_translations'] = entry['ai_translations'][-5:]
                        if len(entry['confidence_scores']) > 10:
                            entry['confidence_scores'] = entry['confidence_scores'][-10:]
            
            logger.info(f"Analyzed {len(arabic_terms)} Arabic terms, discovered {len(self.discovered_terms)} unique terms")
            
        except Exception as e:
            logger.error(f"Error analyzing translation for learning: {e}")
    
    def _suggest_category(self, term: str, context: str) -> str:
        """Suggest appropriate category for a term based on context"""
        context_lower = context.lower()
        
        # Category detection patterns
        if any(word in term for word in ['الله', 'الرحمن', 'الرحيم', 'العزيز', 'الحكيم']):
            return "Qurʾānic Terms"
        elif any(word in context_lower for word in ['صلاة', 'زكاة', 'صوم', 'حج', 'وضوء']):
            return "Fiqh"
        elif any(word in context_lower for word in ['إيمان', 'توحيد', 'شرك', 'كفر']):
            return "ʿAqīdah"
        elif any(word in context_lower for word in ['حديث', 'سنة', 'إسناد', 'متن']):
            return "Ḥadīth Sciences"
        elif any(word in context_lower for word in ['شريعة', 'فقه', 'حكم', 'فتوى']):
            return "Sharīʿah"
        else:
            return "General Islamic Terms"
    
    def _calculate_priority(self, entry: Dict[str, Any]) -> float:
        """Calculate priority score for term addition"""
        try:
            frequency_score = min(entry['frequency'] / 10.0, 1.0)  # Max 1.0 for 10+ occurrences
            confidence_score = sum(entry['confidence_scores']) / len(entry['confidence_scores'])
            recency_score = 1.0  # Recent terms get higher priority
            
            # Bonus for religious terms
            category_bonus = 0.2 if entry['suggested_category'] in ['Qurʾānic Terms', 'ʿAqīdah'] else 0.0
            
            priority = (frequency_score * 0.4 + confidence_score * 0.4 + recency_score * 0.1 + category_bonus) * 100
            return min(priority, 100.0)
            
        except Exception as e:
            logger.error(f"Error calculating priority: {e}")
            return 50.0
    
    def get_high_priority_suggestions(self, min_frequency: int = 2, min_priority: float = 60.0) -> List[Dict[str, Any]]:
        """Get high-priority terms for glossary addition"""
        suggestions = []
        
        for term, entry in self.discovered_terms.items():
            if entry['frequency'] >= min_frequency and entry['priority_score'] >= min_priority:
                # Extract most common AI translation
                translations = entry['ai_translations']
                # Simple approach: use most recent translation
                suggested_translation = translations[-1] if translations else f"[Translation needed for: {term}]"
                
                suggestion = {
                    'arabic': term,
                    'suggested_translation': suggested_translation,
                    'category': entry['suggested_category'],
                    'frequency': entry['frequency'],
                    'priority_score': entry['priority_score'],
                    'average_confidence': sum(entry['confidence_scores']) / len(entry['confidence_scores']),
                    'first_seen': entry['first_seen'],
                    'sample_contexts': entry['contexts'][:3],  # Show first 3 contexts
                    'ready_for_review': True
                }
                suggestions.append(suggestion)
        
        # Sort by priority score descending
        suggestions.sort(key=lambda x: x['priority_score'], reverse=True)
        
        logger.info(f"Generated {len(suggestions)} high-priority glossary suggestions")
        return suggestions
    
    def export_suggestions_for_scholar_review(self, output_file: str = None) -> Dict[str, Any]:
        """Export suggestions in format ready for scholar review"""
        suggestions = self.get_high_priority_suggestions()
        
        export_data = {
            'export_date': datetime.now().isoformat(),
            'total_discovered_terms': len(self.discovered_terms),
            'high_priority_suggestions': len(suggestions),
            'suggestions': suggestions,
            'statistics': {
                'most_frequent_terms': dict(self.term_frequency.most_common(10)),
                'categories_discovered': self._get_category_breakdown(),
                'total_translation_requests_analyzed': sum(self.term_frequency.values())
            }
        }
        
        if output_file:
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(export_data, f, ensure_ascii=False, indent=2)
            logger.info(f"Exported glossary suggestions to {output_file}")
        
        return export_data
    
    def _get_category_breakdown(self) -> Dict[str, int]:
        """Get breakdown of discovered terms by category"""
        categories = defaultdict(int)
        for entry in self.discovered_terms.values():
            categories[entry['suggested_category']] += 1
        return dict(categories)
    
    def mark_term_reviewed(self, term: str, action: str, scholar_notes: str = ""):
        """Mark a term as reviewed by a scholar"""
        if term in self.discovered_terms:
            self.scholar_feedback[term] = {
                'action': action,  # 'approved', 'rejected', 'needs_revision'
                'scholar_notes': scholar_notes,
                'reviewed_date': datetime.now().isoformat()
            }
            logger.info(f"Term '{term}' marked as {action} by scholar")
    
    def get_learning_statistics(self) -> Dict[str, Any]:
        """Get comprehensive learning system statistics"""
        reviewed_count = len(self.scholar_feedback)
        approved_count = sum(1 for feedback in self.scholar_feedback.values() if feedback['action'] == 'approved')
        
        return {
            'total_terms_discovered': len(self.discovered_terms),
            'total_occurrences_analyzed': sum(self.term_frequency.values()),
            'terms_reviewed_by_scholar': reviewed_count,
            'terms_approved_for_glossary': approved_count,
            'approval_rate': approved_count / max(reviewed_count, 1) * 100,
            'top_frequency_terms': dict(self.term_frequency.most_common(10)),
            'category_breakdown': self._get_category_breakdown(),
            'learning_efficiency': len(self.discovered_terms) / max(sum(self.term_frequency.values()), 1) * 100
        }

# Global learning system instance
auto_learning = GlossaryLearningSystem()