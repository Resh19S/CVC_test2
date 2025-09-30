from fuzzywuzzy import fuzz, process
import yaml
import os
import logging
from typing import Dict, List, Any, Optional

logger = logging.getLogger(__name__)

class FuzzySearchService:
    def __init__(self):
        self.rules_data = {}
        self.geographical_areas = {}
        self.traditional_occupations = {}
        self.languages = {}
        self.document_types = {}
        self.is_loaded = False
    
    def load_subcast_rules(self, config_path: str):
        """Load subcast rules for fuzzy matching"""
        try:
            with open(config_path, 'r') as f:
                config = yaml.safe_load(f)
            
            for subcast_id, subcast_info in config['subcasts'].items():
                # Store geographical areas
                self.geographical_areas[subcast_id] = subcast_info.get('geographical_areas', [])
                
                # Extract traditional occupations from all rules
                occupations = []
                for rule_data in subcast_info.get('critical_documents', {}).values():
                    occupations.extend(rule_data.get('traditional_occupations', []))
                for rule_data in subcast_info.get('supporting_documents', {}).values():
                    occupations.extend(rule_data.get('traditional_occupations', []))
                
                self.traditional_occupations[subcast_id] = list(set(filter(None, occupations)))
                
                # Extract languages
                languages = []
                for rule_data in subcast_info.get('supporting_documents', {}).values():
                    languages.extend(rule_data.get('tribal_languages', []))
                
                self.languages[subcast_id] = list(set(filter(None, languages)))
                
                # Extract document types
                doc_types = []
                for rule_id in subcast_info.get('critical_documents', {}):
                    doc_types.append(rule_id.replace('_', ' ').title())
                for rule_id in subcast_info.get('supporting_documents', {}):
                    doc_types.append(rule_id.replace('_', ' ').title())
                
                self.document_types[subcast_id] = doc_types
                
                # Store complete rule data
                self.rules_data[subcast_id] = subcast_info
            
            self.is_loaded = True
            logger.info(f"Loaded fuzzy search rules for {len(config['subcasts'])} subcasts")
            
        except Exception as e:
            logger.error(f"Failed to load subcast rules: {str(e)}")
            raise
    
    def fuzzy_match_location(self, applicant_location: str, subcast_id: str, threshold: int = 70) -> Dict[str, Any]:
        """Fuzzy match birth location against geographical areas"""
        if not applicant_location or subcast_id not in self.geographical_areas:
            return {'match': False, 'score': 0.0, 'matched_area': None, 'similarity': 0}
        
        valid_areas = self.geographical_areas[subcast_id]
        if not valid_areas:
            return {'match': False, 'score': 0.0, 'matched_area': None, 'similarity': 0}
        
        # Try exact match first
        for area in valid_areas:
            if area.lower() in applicant_location.lower() or applicant_location.lower() in area.lower():
                return {
                    'match': True,
                    'score': 1.0,
                    'matched_area': area,
                    'similarity': 100
                }
        
        # Fallback to fuzzy matching
        match = process.extractOne(applicant_location, valid_areas, scorer=fuzz.ratio)
        
        if match and match[1] >= threshold:
            return {
                'match': True,
                'score': match[1] / 100.0,
                'matched_area': match[0],
                'similarity': match[1]
            }
        
        return {'match': False, 'score': 0.0, 'matched_area': None, 'similarity': 0}
    
    def fuzzy_match_occupation(self, family_occupation: str, subcast_id: str, threshold: int = 60) -> Dict[str, Any]:
        """Fuzzy match occupation against traditional occupations"""
        if not family_occupation or subcast_id not in self.traditional_occupations:
            return {'match': False, 'score': 0.0, 'matched_occupation': None, 'similarity': 0}
        
        traditional_jobs = self.traditional_occupations[subcast_id]
        if not traditional_jobs:
            return {'match': False, 'score': 0.0, 'matched_occupation': None, 'similarity': 0}
        
        # Try partial matching for better occupation matching
        match = process.extractOne(family_occupation, traditional_jobs, scorer=fuzz.partial_ratio)
        
        if match and match[1] >= threshold:
            return {
                'match': True,
                'score': match[1] / 100.0,
                'matched_occupation': match[0],
                'similarity': match[1]
            }
        
        return {'match': False, 'score': 0.0, 'matched_occupation': None, 'similarity': 0}
    
    def fuzzy_match_language(self, mother_tongue: str, subcast_id: str, threshold: int = 70) -> Dict[str, Any]:
        """Fuzzy match language against tribal languages"""
        if not mother_tongue or subcast_id not in self.languages:
            return {'match': False, 'score': 0.0, 'matched_language': None, 'similarity': 0}
        
        tribal_langs = self.languages[subcast_id]
        if not tribal_langs:
            return {'match': False, 'score': 0.0, 'matched_language': None, 'similarity': 0}
        
        match = process.extractOne(mother_tongue, tribal_langs, scorer=fuzz.ratio)
        
        if match and match[1] >= threshold:
            return {
                'match': True,
                'score': match[1] / 100.0,
                'matched_language': match[0],
                'similarity': match[1]
            }
        
        return {'match': False, 'score': 0.0, 'matched_language': None, 'similarity': 0}
    
    def fuzzy_match_document_types(self, document_summaries: List[str], subcast_id: str, threshold: int = 60) -> List[Dict[str, Any]]:
        """Fuzzy match document summaries against expected document types"""
        if not document_summaries or subcast_id not in self.document_types:
            return []
        
        expected_types = self.document_types[subcast_id]
        matches = []
        
        for summary in document_summaries:
            if not summary:
                continue
                
            # Check against each expected document type
            for doc_type in expected_types:
                similarity = fuzz.partial_ratio(summary.lower(), doc_type.lower())
                
                if similarity >= threshold:
                    matches.append({
                        'document_summary': summary,
                        'matched_type': doc_type,
                        'similarity': similarity,
                        'score': similarity / 100.0
                    })
        
        return matches
    
    def structured_search(self, applicant_data: Dict[str, Any], subcast_id: str) -> Dict[str, Any]:
        """Perform comprehensive fuzzy search across all criteria"""
        if not self.is_loaded:
            raise Exception("FuzzySearch service not loaded")
        
        try:
            applicant = applicant_data.get('applicant', {})
            documents = applicant_data.get('documents', [])
            
            results = {
                'location_match': {'match': False, 'score': 0.0},
                'occupation_match': {'match': False, 'score': 0.0},
                'language_match': {'match': False, 'score': 0.0},
                'document_matches': [],
                'total_score': 0.0,
                'match_count': 0
            }
            
            # Location matching
            if applicant.get('birth_place'):
                location_result = self.fuzzy_match_location(
                    applicant['birth_place'], subcast_id
                )
                results['location_match'] = location_result
                if location_result['match']:
                    results['total_score'] += location_result['score']
                    results['match_count'] += 1
            
            # Occupation matching
            if applicant.get('family_occupation'):
                occupation_result = self.fuzzy_match_occupation(
                    applicant['family_occupation'], subcast_id
                )
                results['occupation_match'] = occupation_result
                if occupation_result['match']:
                    results['total_score'] += occupation_result['score']
                    results['match_count'] += 1
            
            # Language matching
            if applicant.get('mother_tongue'):
                language_result = self.fuzzy_match_language(
                    applicant['mother_tongue'], subcast_id
                )
                results['language_match'] = language_result
                if language_result['match']:
                    results['total_score'] += language_result['score']
                    results['match_count'] += 1
            
            # Document type matching
            document_summaries = [doc.get('summary', '') for doc in documents if doc.get('summary')]
            doc_matches = self.fuzzy_match_document_types(document_summaries, subcast_id)
            results['document_matches'] = doc_matches
            
            if doc_matches:
                # Average document match score
                avg_doc_score = sum(match['score'] for match in doc_matches) / len(doc_matches)
                results['total_score'] += avg_doc_score
                results['match_count'] += 1
            
            # Calculate average score
            if results['match_count'] > 0:
                results['average_score'] = results['total_score'] / results['match_count']
            else:
                results['average_score'] = 0.0
            
            return results
            
        except Exception as e:
            logger.error(f"Structured search failed: {str(e)}")
            raise
    
    def check_exclusion_criteria(self, applicant_data: Dict[str, Any], subcast_id: str) -> List[Dict[str, Any]]:
        """Check exclusion criteria using fuzzy matching"""
        violations = []
        
        try:
            if subcast_id not in self.rules_data:
                return violations
            
            subcast_config = self.rules_data[subcast_id]
            exclusion_criteria = subcast_config.get('exclusion_criteria', [])
            
            applicant = applicant_data.get('applicant', {})
            documents = applicant_data.get('documents', [])
            
            for criterion in exclusion_criteria:
                rule = criterion['rule']
                
                if rule == "koli_without_mahadev":
                    # Check if any document mentions "Koli" without "Mahadev"
                    for doc in documents:
                        ocr_text = doc.get('ocr_text', '').lower()
                        summary = doc.get('summary', '').lower()
                        
                        # Use fuzzy matching to detect "koli" variants
                        koli_similarity = max(
                            fuzz.partial_ratio('koli', ocr_text),
                            fuzz.partial_ratio('koli', summary)
                        )
                        
                        mahadev_similarity = max(
                            fuzz.partial_ratio('mahadev', ocr_text),
                            fuzz.partial_ratio('mahadev', summary)
                        )
                        
                        if koli_similarity >= 80 and mahadev_similarity < 50:
                            violations.append({
                                'rule': rule,
                                'description': criterion['description'],
                                'penalty': criterion['weight_penalty'],
                                'evidence': f"Document {doc.get('doc_id')} contains 'Koli' without 'Mahadev'"
                            })
            
            return violations
            
        except Exception as e:
            logger.error(f"Failed to check exclusion criteria: {str(e)}")
            return []
    
    def get_service_stats(self) -> Dict[str, Any]:
        """Get service statistics"""
        return {
            "is_loaded": self.is_loaded,
            "subcasts_loaded": len(self.rules_data),
            "total_geographical_areas": sum(len(areas) for areas in self.geographical_areas.values()),
            "total_occupations": sum(len(occs) for occs in self.traditional_occupations.values()),
            "total_languages": sum(len(langs) for langs in self.languages.values())
        }
    
    def health_check(self) -> bool:
        """Check if service is healthy"""
        return self.is_loaded and len(self.rules_data) > 0