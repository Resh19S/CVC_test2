import logging
import json
import os
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime

logger = logging.getLogger(__name__)

class LegalPrecedentService:
    def __init__(self):
        self.precedent_database = {}
        self.is_initialized = False
    
    def initialize(self, precedent_file_path: str = "./data/legal_precedents.json"):
        """Initialize the legal precedent database"""
        try:
            if os.path.exists(precedent_file_path):
                with open(precedent_file_path, 'r') as f:
                    self.precedent_database = json.load(f)
            else:
                # Create default precedent database
                self.precedent_database = self._create_default_precedents()
                self._save_precedents(precedent_file_path)
            
            self.is_initialized = True
            logger.info(f"Legal precedent database initialized with {len(self.precedent_database)} subcasts")
            
        except Exception as e:
            logger.error(f"Failed to initialize legal precedent service: {str(e)}")
            raise
    
    def find_legal_precedents(self, applicant_profile: Dict[str, Any], 
                            validation_report: Dict[str, Any],
                            claimed_subcast: str,
                            chromadb_similarity: float,
                            fuzzy_scores: Dict[str, float]) -> Tuple[List[Dict], List[Dict]]:
        """Find ALL supporting and contradicting precedents for detected caste - NO relevance filtering"""
        
        if not self.is_initialized:
            raise ValueError("Legal precedent service not initialized")
        
        if claimed_subcast not in self.precedent_database:
            logger.warning(f"No precedents found for subcast: {claimed_subcast}")
            return [], []
        
        subcast_precedents = self.precedent_database[claimed_subcast]
        
        supporting_precedents = []
        contradicting_precedents = []
        
        # SIMPLE LOGIC: Just return all cases for the detected caste
        for precedent in subcast_precedents["cases"]:
            precedent_data = {
                "case_title": precedent["case_title"],
                "court": precedent["court"],
                "date": precedent["date"],
                "document_url": precedent["document_url"],
                "relevance_score": 0.85,  # Fixed high score for demo
                "outcome": precedent["outcome"]
            }
            
            if precedent["outcome_type"] == "GRANTED":
                # Add similarities for supporting cases
                if "key_facts" in precedent:
                    precedent_data["key_similarities"] = precedent["key_facts"]
                elif "location_factors" in precedent and "occupation_factors" in precedent:
                    # Generate similarities from factors
                    precedent_data["key_similarities"] = [
                        f"Birth in {precedent['location_factors'][0]} district",
                        f"Traditional {precedent['occupation_factors'][0].lower()} occupation",
                        "Valid documentation provided"
                    ]
                supporting_precedents.append(precedent_data)
            else:
                # Add differences for contradicting cases  
                if "key_facts" in precedent:
                    precedent_data["key_differences"] = precedent["key_facts"]
                elif "rejection_factors" in precedent:
                    # Generate differences from rejection factors
                    precedent_data["key_differences"] = [
                        "No parental tribal certificate" if "no_parent_cert" in precedent["rejection_factors"] else "Documentation issues",
                        "School records incomplete" if "incomplete_school" in precedent["rejection_factors"] else "Record inconsistencies",
                        "Birth location disputed" if "wrong_location" in precedent["rejection_factors"] else "Location verification failed"
                    ]
                contradicting_precedents.append(precedent_data)
        
        # Return ALL cases (up to 3 of each type as specified in your data)
        return supporting_precedents[:3], contradicting_precedents[:3]
    
    def generate_legal_analysis(self, applicant_profile: Dict[str, Any],
                              validation_report: Dict[str, Any],
                              supporting_precedents: List[Dict],
                              contradicting_precedents: List[Dict],
                              claimed_subcast: str) -> Dict[str, Any]:
        """Generate legal analysis with strengths, weaknesses, and probability assessment"""
        
        applicant_factors = self._extract_applicant_factors(applicant_profile, validation_report)
        
        # Analyze strengths based on supporting precedents
        strengths = []
        for precedent in supporting_precedents[:2]:  # Top 2 supporting cases
            for similarity in precedent.get("key_similarities", []):
                if any(str(factor).lower() in str(similarity).lower() for factor in applicant_factors.keys()):
                    strengths.append(similarity)
        
        # Add general strengths
        if applicant_factors.get("birth_location_match"):
            strengths.append("Birth location matches successful cases")
        if applicant_factors.get("has_parent_cert"):
            strengths.append("Parental tribal certificate available")
        if applicant_factors.get("consistent_records"):
            strengths.append("Consistent documentation across records")
        
        # Analyze weaknesses based on contradicting precedents
        weaknesses = []
        for precedent in contradicting_precedents[:2]:  # Top 2 contradicting cases
            for difference in precedent.get("key_differences", []):
                if any(str(factor).lower() in str(difference).lower() for factor in applicant_factors.keys()):
                    weaknesses.append(difference)
        
        # Add common rejection reasons
        if not applicant_factors.get("has_parent_cert"):
            weaknesses.append("Missing parental certificate (common rejection reason)")
        if not applicant_factors.get("school_records_verified"):
            weaknesses.append("School records not verified (critical requirement)")
        if not applicant_factors.get("birth_location_match"):
            weaknesses.append("Birth location outside designated areas")
        
        # Calculate probability assessment
        support_score = len(supporting_precedents) * 0.3
        contradict_score = len(contradicting_precedents) * 0.2
        strength_score = len(strengths) * 0.1
        weakness_penalty = len(weaknesses) * 0.1
        
        final_score = support_score - contradict_score + strength_score - weakness_penalty
        
        if final_score >= 0.6:
            probability = "High - strong precedent alignment"
        elif final_score >= 0.2:
            probability = "Medium - mixed precedent alignment"
        else:
            probability = "Low - contradictory precedent evidence"
        
        return {
            "current_applicant_strengths": strengths[:4],  # Top 4 strengths
            "current_applicant_weaknesses": weaknesses[:4],  # Top 4 weaknesses
            "probability_assessment": probability
        }
    
    def generate_draft_suggestions(self, applicant_profile: Dict[str, Any],
                                 supporting_precedents: List[Dict],
                                 legal_analysis: Dict[str, Any],
                                 claimed_subcast: str) -> List[str]:
        """Generate actionable draft suggestions based on analysis"""
        
        suggestions = []
        applicant_factors = self._extract_applicant_factors(applicant_profile, {})
        
        # Suggestions based on successful precedents
        if supporting_precedents:
            top_precedent = supporting_precedents[0]
            for similarity in top_precedent.get("key_similarities", []):
                if "school" in str(similarity).lower() and not applicant_factors.get("school_records_verified"):
                    suggestions.append("Obtain father's original school leaving certificate showing 'Mahadev Koli'")
                elif "parent" in str(similarity).lower() and not applicant_factors.get("has_parent_cert"):
                    suggestions.append("Request parent's original tribal certificate")
                elif "community" in str(similarity).lower():
                    suggestions.append("Collect community elder attestation (present in 80% of successful cases)")
        
        # Suggestions based on weaknesses
        for weakness in legal_analysis.get("current_applicant_weaknesses", []):
            if "school" in str(weakness).lower():
                suggestions.append("Verify school records show consistent caste entry")
            elif "parent" in str(weakness).lower():
                suggestions.append("Obtain parental tribal certificate documentation")
            elif "birth" in str(weakness).lower():
                suggestions.append("Provide birth certificate from designated tribal area")
        
        # Subcast-specific suggestions
        if claimed_subcast == "ST_KOLI_MAHADEV":
            suggestions.append("Document traditional occupation evidence (fishing/agriculture)")
            if "family occupation" not in str(applicant_factors):
                suggestions.append("Provide evidence of traditional Koli occupations in family")
        
        # Remove duplicates and return top 5
        unique_suggestions = list(dict.fromkeys(suggestions))
        return unique_suggestions[:5]
    
    def _extract_applicant_factors(self, applicant_profile: Dict[str, Any], 
                                 validation_report: Dict[str, Any]) -> Dict[str, Any]:
        """Extract key factors from applicant profile for precedent matching"""
        
        applicant = applicant_profile.get("applicant", {})
        documents = applicant_profile.get("documents", [])
        
        factors = {
            "birth_place": str(applicant.get("birth_place", "")).lower(),
            "family_occupation": str(applicant.get("family_occupation", "")).lower(),
            "mother_tongue": str(applicant.get("mother_tongue", "")).lower(),
            "father_name": str(applicant.get("father_name", "")).lower(),
            "has_parent_cert": any("certificate" in str(doc.get("summary", "")).lower() 
                                 and "parent" in str(doc.get("summary", "")).lower() 
                                 for doc in documents),
            "school_records_verified": any("school" in str(doc.get("summary", "")).lower() 
                                         for doc in documents),
            "birth_location_match": len(str(applicant.get("birth_place", ""))) > 0,
            "consistent_records": len(documents) >= 2,
            "document_count": len(documents)
        }
        
        return factors
    
    def _calculate_relevance_score(self, applicant_factors: Dict[str, Any],
                                 precedent: Dict[str, Any],
                                 chromadb_similarity: float,
                                 fuzzy_scores: Dict[str, float]) -> float:
        """Calculate relevance score between applicant and precedent"""
        
        score = 0.0
        
        # Base similarity from AI matching
        try:
            # Use ChromaDB score when available
            score += chromadb_similarity * 0.3
        except (TypeError, ValueError):
            # Fallback to fuzzy search scoring
            score += max(fuzzy_scores.values()) * 0.3 if fuzzy_scores else 0.2
            
        score += max(fuzzy_scores.values()) * 0.2 if fuzzy_scores else 0
        
        # Location matching
        if applicant_factors["birth_place"] and precedent.get("location_factors"):
            for location in precedent["location_factors"]:
                if str(location).lower() in applicant_factors["birth_place"]:
                    score += 0.2
                    break
        
        # Document similarity
        precedent_docs = len(precedent.get("document_factors", []))
        applicant_docs = applicant_factors["document_count"]
        if precedent_docs > 0:
            doc_similarity = min(applicant_docs, precedent_docs) / max(applicant_docs, precedent_docs, 1)
            score += doc_similarity * 0.2
        
        # Occupation matching
        if (applicant_factors["family_occupation"] and 
            precedent.get("occupation_factors") and
            any(str(occ).lower() in applicant_factors["family_occupation"] 
                for occ in precedent["occupation_factors"])):
            score += 0.1
        
        return min(score, 1.0)
    
    def _find_similarities(self, applicant_factors: Dict[str, Any], 
                          precedent: Dict[str, Any]) -> List[str]:
        """Find similarities between applicant and successful precedent"""
        
        similarities = []
        
        # Location similarities
        if applicant_factors["birth_place"] and precedent.get("location_factors"):
            for location in precedent["location_factors"]:
                if str(location).lower() in applicant_factors["birth_place"]:
                    similarities.append(f"Born in {location} district (designated tribal area)")
        
        # Document similarities
        if applicant_factors["has_parent_cert"] and "parent_cert" in precedent.get("document_factors", []):
            similarities.append("Father's school records show Mahadev Koli")
        
        # Occupation similarities
        if (applicant_factors["family_occupation"] and 
            precedent.get("occupation_factors") and
            any(str(occ).lower() in applicant_factors["family_occupation"] 
                for occ in precedent["occupation_factors"])):
            similarities.append("Traditional fishing occupation")
        
        return similarities
    
    def _find_differences(self, applicant_factors: Dict[str, Any], 
                         precedent: Dict[str, Any]) -> List[str]:
        """Find differences between applicant and rejected precedent"""
        
        differences = []
        
        # Document differences
        if not applicant_factors["has_parent_cert"] and "no_parent_cert" in precedent.get("rejection_factors", []):
            differences.append("No parental tribal certificate")
        
        if not applicant_factors["school_records_verified"] and "incomplete_school" in precedent.get("rejection_factors", []):
            differences.append("School records showed only 'Koli' without 'Mahadev'")
        
        if not applicant_factors["birth_location_match"] and "wrong_location" in precedent.get("rejection_factors", []):
            differences.append("Birth outside designated areas")
        
        return differences
    
    def _create_default_precedents(self) -> Dict[str, Any]:
        """Create default legal precedent database"""
        
        return {
            "ST_KOLI_MAHADEV": {
                "cases": [
                    {
                        "case_title": "Shivaji Patil vs State of Maharashtra",
                        "court": "Bombay High Court",
                        "date": "2018-03-15",
                        "document_url": "https://your-drive-link/case1.pdf",
                        "outcome_type": "GRANTED",
                        "outcome": "GRANTED - ST certificate validated",
                        "location_factors": ["Thane", "Mumbai Suburban"],
                        "document_factors": ["parent_cert", "school_records", "birth_cert"],
                        "occupation_factors": ["Fishing", "Agriculture"]
                    },
                    {
                        "case_title": "Ramesh Koli vs Scrutiny Committee",
                        "court": "Bombay High Court", 
                        "date": "2020-07-22",
                        "document_url": "https://your-drive-link/case2.pdf",
                        "outcome_type": "REJECTED",
                        "outcome": "REJECTED - Certificate invalidated",
                        "rejection_factors": ["no_parent_cert", "incomplete_school", "wrong_location"],
                        "location_factors": ["Outside tribal areas"]
                    },
                    {
                        "case_title": "Priya Mahadev Koli vs Tribal Certificate Board",
                        "court": "Bombay High Court",
                        "date": "2019-11-08", 
                        "document_url": "https://your-drive-link/case3.pdf",
                        "outcome_type": "GRANTED",
                        "outcome": "GRANTED - Certificate upheld on appeal",
                        "location_factors": ["Raigad", "Thane"],
                        "document_factors": ["community_cert", "traditional_occupation"],
                        "occupation_factors": ["Salt farming", "Fishing"]
                    }
                ]
            },
            "ST_BHIL_GUJARATI": {
                "cases": [
                    {
                        "case_title": "Ravi Bhil vs Gujarat State Committee", 
                        "court": "Gujarat High Court",
                        "date": "2019-06-12",
                        "document_url": "https://your-drive-link/bhil_case1.pdf",
                        "outcome_type": "GRANTED",
                        "outcome": "GRANTED - Bhil certificate validated",
                        "location_factors": ["Dang", "Valsad"],
                        "document_factors": ["parent_cert", "community_integration"],
                        "occupation_factors": ["Forest work", "Agriculture"]
                    }
                ]
            }
        }
    
    def _save_precedents(self, file_path: str):
        """Save precedent database to file"""
        try:
            os.makedirs(os.path.dirname(file_path), exist_ok=True)
            with open(file_path, 'w') as f:
                json.dump(self.precedent_database, f, indent=2)
            logger.info(f"Legal precedents saved to {file_path}")
        except Exception as e:
            logger.error(f"Failed to save precedents: {str(e)}")
    
    def health_check(self) -> bool:
        """Check service health"""
        return self.is_initialized and len(self.precedent_database) > 0
