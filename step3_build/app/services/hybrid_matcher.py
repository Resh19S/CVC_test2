import logging
from typing import Dict, Any, List, Optional
import yaml
import os
from datetime import datetime
import time # Added for analyze_draft method

from .chromadb_service import ChromaDBService
from .fuzzysearch_service import FuzzySearchService
from .llm_service import LLMService
from .legal_precedent_service import LegalPrecedentService
from .caste_detection_service import CasteDetectionService # Added import

logger = logging.getLogger(__name__)

class HybridSubcastMatcher:
    def __init__(self):
        self.chromadb_service = ChromaDBService(
            host=os.getenv("CHROMADB_HOST", "localhost"),
            port=int(os.getenv("CHROMADB_PORT", "8000"))
        )
        self.fuzzysearch_service = FuzzySearchService()
        self.llm_service = LLMService()
        self.legal_precedent_service = LegalPrecedentService()
        self.caste_detector = CasteDetectionService() # Added service initialization
        
        self.config = None
        self.is_initialized = False
        
    def initialize(self):
        """Initialize all services and load configuration"""
        try:
            # Load configuration
            config_path = os.getenv("SUBCAST_CONFIG_PATH", "./config/subcast_rules.yaml")
            with open(config_path, 'r') as f:
                self.config = yaml.safe_load(f)
            
            # Initialize services
            self.chromadb_service.connect()
            self.fuzzysearch_service.load_subcast_rules(config_path)
            self.legal_precedent_service.initialize()
            
            self.is_initialized = True
            logger.info("HybridSubcastMatcher initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize HybridSubcastMatcher: {str(e)}")
            raise
    
    def evaluate_applicant(self, applicant_profile: Dict[str, Any], 
                          validation_report: Dict[str, Any], 
                          claimed_subcast: str) -> Dict[str, Any]:
        """Main evaluation method - now returns legal analysis instead of technical scoring"""
        
        if not self.is_initialized:
            self.initialize()
        
        try:
            # Verify subcast exists in config
            if claimed_subcast not in self.config['subcasts']:
                raise ValueError(f"Unknown subcast: {claimed_subcast}")
            
            subcast_config = self.config['subcasts'][claimed_subcast]
            
            # Create applicant description for ChromaDB
            applicant_desc = self.chromadb_service.create_applicant_description(applicant_profile)
            
            # Perform hybrid search for similarity scoring
            chromadb_results = self.chromadb_service.semantic_search(
                applicant_desc, claimed_subcast, n_results=15
            )
            
            fuzzysearch_results = self.fuzzysearch_service.structured_search(
                applicant_profile, claimed_subcast
            )
            
            # Calculate average similarities for precedent matching
            chromadb_avg_similarity = (
                sum(chromadb_results.get('similarities', [])) / 
                len(chromadb_results.get('similarities', [])) if chromadb_results.get('similarities') else 0.0
            )
            
            fuzzy_scores = {
                'location': fuzzysearch_results.get('location_match', {}).get('score', 0.0),
                'occupation': fuzzysearch_results.get('occupation_match', {}).get('score', 0.0),
                'language': fuzzysearch_results.get('language_match', {}).get('score', 0.0),
                'documents': fuzzysearch_results.get('average_score', 0.0)
            }
            
            # Find legal precedents using the legal service
            supporting_precedents, contradicting_precedents = (
                self.legal_precedent_service.find_legal_precedents(
                    applicant_profile, validation_report, claimed_subcast,
                    chromadb_avg_similarity, fuzzy_scores
                )
            )
            
            # Generate legal analysis
            legal_analysis = self.legal_precedent_service.generate_legal_analysis(
                applicant_profile, validation_report, 
                supporting_precedents, contradicting_precedents, claimed_subcast
            )
            
            # Generate draft suggestions
            draft_suggestions = self.legal_precedent_service.generate_draft_suggestions(
                applicant_profile, supporting_precedents, legal_analysis, claimed_subcast
            )
            
            # Build legal analysis response
            legal_analysis_result = {
                "applicant_id": applicant_profile.get('application_id'),
                "claimed_subcast": claimed_subcast,
                "supporting_precedents": supporting_precedents,
                "contradicting_precedents": contradicting_precedents,
                "legal_analysis": legal_analysis,
                "draft_suggestions": draft_suggestions
            }
            
            return {
                "subcast_legal_analysis": legal_analysis_result
            }
            
        except Exception as e:
            logger.error(f"Legal analysis failed for {applicant_profile.get('application_id')}: {str(e)}")
            raise
    
    def analyze_draft(self, draft_text: str) -> Dict[str, Any]:
        """New method: Analyze uploaded draft and return court cases"""
        
        # 1. Detect caste from draft
        detected_caste = self.caste_detector.detect_caste_from_text(draft_text)
        if not detected_caste:
            raise ValueError("Could not detect caste from uploaded draft")
        
        # 2. Extract gaps from draft text
        gaps = self.caste_detector.extract_gaps_from_text(draft_text)
        
        # 3. Create mock applicant profile based on detected info
        applicant_profile = {
            "application_id": f"DRAFT-{int(time.time())}",
            "applicant": {
                "first_name": "Draft",
                "last_name": "Analysis",
                "birth_place": "Detected from draft",
                "family_occupation": "As per draft"
            },
            "documents": [{"doc_id": "1", "summary": "Administrative draft uploaded"}]
        }
        
        validation_report = {
            "application_id": applicant_profile["application_id"],
            "checks": [],
            "overall_status": "draft_analysis"
        }
        
        # 4. Use existing legal precedent analysis
        return self.evaluate_applicant(applicant_profile, validation_report, detected_caste)
    
    # KEEP OLD METHOD FOR BACKWARD COMPATIBILITY
    def evaluate_applicant_old(self, applicant_profile: Dict[str, Any], 
                          validation_report: Dict[str, Any], 
                          claimed_subcast: str) -> Dict[str, Any]:
        """Old evaluation method with technical scoring - kept for backward compatibility"""
        
        if not self.is_initialized:
            self.initialize()
        
        try:
            # Verify subcast exists in config
            if claimed_subcast not in self.config['subcasts']:
                raise ValueError(f"Unknown subcast: {claimed_subcast}")
            
            subcast_config = self.config['subcasts'][claimed_subcast]
            
            # Create applicant description for ChromaDB
            applicant_desc = self.chromadb_service.create_applicant_description(applicant_profile)
            
            # Perform hybrid search
            chromadb_results = self.chromadb_service.semantic_search(
                applicant_desc, claimed_subcast, n_results=15
            )
            
            fuzzysearch_results = self.fuzzysearch_service.structured_search(
                applicant_profile, claimed_subcast
            )
            
            # Check exclusion criteria
            exclusion_violations = self.fuzzysearch_service.check_exclusion_criteria(
                applicant_profile, claimed_subcast
            )
            
            # Evaluate individual rules
            rule_evaluations = self._evaluate_individual_rules(
                applicant_profile, claimed_subcast, chromadb_results, fuzzysearch_results
            )
            
            # Calculate hybrid scores
            scores = self._calculate_hybrid_scores(
                rule_evaluations, exclusion_violations, subcast_config
            )
            
            # Analyze document priorities
            doc_analysis = self._analyze_document_priorities(
                rule_evaluations, subcast_config
            )
            
            # Generate recommendation
            recommendation = self._generate_recommendation(
                scores, rule_evaluations, doc_analysis
            )
            
            # Build evaluation report
            evaluation_report = {
                "applicant_id": applicant_profile.get('application_id'),
                "claimed_subcast": claimed_subcast,
                "evaluation_timestamp": datetime.utcnow().isoformat(),
                "evaluation_method": "hybrid_chromadb_fuzzysearch",
                "scores": scores,
                "rule_evaluations": rule_evaluations,
                "document_priority_analysis": doc_analysis,
                "recommendation": recommendation
            }
            
            # Generate LLM summary
            admin_summary = None
            if self.llm_service.is_available:
                admin_summary = self.llm_service.generate_admin_summary(evaluation_report)
            
            return {
                "subcast_evaluation_report": evaluation_report,
                "admin_decision_summary": admin_summary or self._generate_fallback_summary(evaluation_report)
            }
            
        except Exception as e:
            logger.error(f"Evaluation failed for {applicant_profile.get('application_id')}: {str(e)}")
            raise
    
    def _evaluate_individual_rules(self, applicant_profile: Dict[str, Any], 
                                 claimed_subcast: str, 
                                 chromadb_results: Dict[str, Any],
                                 fuzzysearch_results: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Evaluate each rule individually using hybrid results"""
        
        subcast_config = self.config['subcasts'][claimed_subcast]
        rule_evaluations = []
        
        # Get all rules (critical + supporting)
        all_rules = {}
        all_rules.update(subcast_config.get('critical_documents', {}))
        all_rules.update(subcast_config.get('supporting_documents', {}))
        
        # Match ChromaDB results by rule type
        chromadb_by_rule = {}
        for i, metadata in enumerate(chromadb_results.get('metadatas', [])):
            rule_type = metadata.get('rule_type')
            if rule_type:
                chromadb_by_rule[rule_type] = {
                    'similarity': chromadb_results['similarities'][i],
                    'metadata': metadata
                }
        
        # Process FuzzySearch results
        fuzzy_scores = {
            'location': fuzzysearch_results.get('location_match', {}).get('score', 0.0),
            'occupation': fuzzysearch_results.get('occupation_match', {}).get('score', 0.0),
            'language': fuzzysearch_results.get('language_match', {}).get('score', 0.0),
            'documents': fuzzysearch_results.get('average_score', 0.0)
        }
        
        # Evaluate each rule
        for rule_id, rule_config in all_rules.items():
            chromadb_match = chromadb_by_rule.get(rule_id, {})
            
            # Calculate similarity and fuzzy match scores
            similarity_score = chromadb_match.get('similarity', 0.0)
            
            # Map rule types to fuzzy search results
            fuzzy_score = 0.0
            if 'birth' in rule_id or 'location' in rule_id:
                fuzzy_score = fuzzy_scores['location']
            elif 'occupation' in rule_id:
                fuzzy_score = fuzzy_scores['occupation']
            elif 'language' in rule_id:
                fuzzy_score = fuzzy_scores['language']
            else:
                fuzzy_score = fuzzy_scores['documents']
            
            # Combine scores based on rule type
            if rule_config['priority'] == 'TOP_3':
                # Critical rules need both semantic similarity AND fuzzy match
                combined_score = (similarity_score * 0.6 + fuzzy_score * 0.4) * rule_config['weight']
                passed = similarity_score >= 0.7 and (fuzzy_score >= 0.7 or similarity_score >= 0.8)
            else:
                # Supporting rules can pass on either score
                combined_score = max(similarity_score, fuzzy_score) * rule_config['weight']
                passed = similarity_score >= 0.6 or fuzzy_score >= 0.6
            
            # Generate evidence description
            evidence = self._generate_rule_evidence(
                rule_id, rule_config, applicant_profile, chromadb_match, 
                {'fuzzy_score': fuzzy_score, 'fuzzy_results': fuzzysearch_results}, passed
            )
            
            rule_evaluations.append({
                "rule_id": rule_id,
                "rule_description": rule_config['description'],
                "priority": rule_config['priority'],
                "weight": rule_config['weight'],
                "chromadb_similarity": similarity_score,
                "fuzzysearch_score": fuzzy_score,
                "combined_score": combined_score,
                "passed": passed,
                "evidence": evidence,
                "supporting_documents": self._find_supporting_documents(rule_id, applicant_profile)
            })
        
        return rule_evaluations
    
    def _calculate_hybrid_scores(self, rule_evaluations: List[Dict[str, Any]], 
                               exclusion_violations: List[Dict[str, Any]],
                               subcast_config: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate final hybrid scores"""
        
        # Sum up rule scores
        total_score = sum(r['combined_score'] for r in rule_evaluations)
        max_possible = sum(r['weight'] for r in rule_evaluations)
        
        # Calculate component scores
        chromadb_avg = sum(r['chromadb_similarity'] for r in rule_evaluations) / len(rule_evaluations) if rule_evaluations else 0
        fuzzysearch_matches = sum(1 for r in rule_evaluations if r['fuzzysearch_score'] > 0.6)
        fuzzysearch_ratio = fuzzysearch_matches / len(rule_evaluations) if rule_evaluations else 0
        
        # Document priority scoring
        top3_rules = [r for r in rule_evaluations if r['priority'] == 'TOP_3']
        top3_passed = sum(1 for r in top3_rules if r['passed'])
        top3_priority_score = (top3_passed / len(top3_rules)) if top3_rules else 0
        
        # Legal precedent penalties
        legal_penalty = sum(v.get('penalty', 0) for v in exclusion_violations)
        
        # Final percentage
        adjusted_score = max(0, total_score + legal_penalty)
        final_percentage = (adjusted_score / max_possible * 100) if max_possible > 0 else 0
        
        return {
            "chromadb_similarity": round(chromadb_avg, 3),
            "fuzzysearch_exact": round(fuzzysearch_ratio, 3),
            "document_priority": round(top3_priority_score, 3),
            "legal_precedent_penalty": legal_penalty,
            "raw_score": round(total_score, 2),
            "max_possible": round(max_possible, 2),
            "final_percentage": round(final_percentage, 1)
        }
    
    def _analyze_document_priorities(self, rule_evaluations: List[Dict[str, Any]], 
                                   subcast_config: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze TOP 3 vs BOTTOM 3 document performance"""
        
        top3_rules = [r for r in rule_evaluations if r['priority'] == 'TOP_3']
        bottom3_rules = [r for r in rule_evaluations if r['priority'] == 'BOTTOM_3']
        
        top3_details = []
        for rule in top3_rules:
            status = "PRESENT" if rule['passed'] else "MISSING"
            impact = rule['combined_score'] if rule['passed'] else -rule['weight']
            
            top3_details.append({
                "doc": rule['rule_id'].replace('_', ' ').title(),
                "status": status,
                "impact": round(impact, 1)
            })
        
        bottom3_details = []
        bottom3_bonus = 0
        for rule in bottom3_rules:
            if rule['passed']:
                bottom3_bonus += rule['combined_score']
                bottom3_details.append({
                    "doc": rule['rule_id'].replace('_', ' ').title(),
                    "status": "PRESENT",
                    "impact": round(rule['combined_score'], 1)
                })
        
        return {
            "top_3_critical": {
                "present": len([r for r in top3_rules if r['passed']]),
                "missing": len([r for r in top3_rules if not r['passed']]),
                "score_impact": "HIGH_NEGATIVE" if len([r for r in top3_rules if not r['passed']]) > 1 else "MODERATE",
                "details": top3_details
            },
            "bottom_3_supporting": {
                "present": len([r for r in bottom3_rules if r['passed']]),
                "missing": len([r for r in bottom3_rules if not r['passed']]),
                "score_impact": "POSITIVE" if bottom3_bonus > 0 else "NEUTRAL",
                "bonus_points": round(bottom3_bonus, 1)
            }
        }
    
    def _generate_recommendation(self, scores: Dict[str, Any], 
                               rule_evaluations: List[Dict[str, Any]],
                               doc_analysis: Dict[str, Any]) -> Dict[str, Any]:
        """Generate final recommendation based on scores and analysis"""
        
        percentage = scores['final_percentage']
        approval_threshold = float(os.getenv("APPROVAL_THRESHOLD", "70.0"))
        review_threshold = float(os.getenv("REVIEW_THRESHOLD", "50.0"))
        
        if percentage >= approval_threshold:
            decision = "APPROVE"
            confidence = "HIGH" if percentage >= 80 else "MEDIUM"
        elif percentage >= review_threshold:
            decision = "MANUAL_REVIEW"
            confidence = "MEDIUM"
        else:
            decision = "REJECT"
            confidence = "HIGH" if percentage < 30 else "MEDIUM"
        
        # Determine primary reason
        failed_critical = [r for r in rule_evaluations if r['priority'] == 'TOP_3' and not r['passed']]
        
        if failed_critical:
            primary_reason = f"Missing critical documents: {', '.join([r['rule_id'].replace('_', ' ') for r in failed_critical[:2]])}"
            action_required = f"Request {', '.join([r['rule_description'].lower() for r in failed_critical[:2]])}"
        elif decision == "APPROVE":
            primary_reason = "All critical requirements satisfied"
            action_required = "No additional action required"
        else:
            primary_reason = f"Insufficient evidence for eligibility ({percentage}%)"
            action_required = "Review documentation and evidence quality"
        
        return {
            "decision": decision,
            "confidence": confidence,
            "primary_reason": primary_reason,
            "action_required": action_required,
            "estimated_approval_probability": min(1.0, percentage / 100.0)
        }
    
    def _generate_rule_evidence(self, rule_id: str, rule_config: Dict[str, Any],
                              applicant_profile: Dict[str, Any],
                              chromadb_match: Dict[str, Any],
                              fuzzy_match: Dict[str, Any],
                              passed: bool) -> str:
        """Generate evidence description for a rule"""
        
        applicant = applicant_profile.get('applicant', {})
        documents = applicant_profile.get('documents', [])
        fuzzy_score = fuzzy_match.get('fuzzy_score', 0.0)
        fuzzy_results = fuzzy_match.get('fuzzy_results', {})
        
        if rule_id == "parent_tribal_certificate":
            if applicant.get('father_name') and any('certificate' in doc.get('summary', '').lower() 
                                                   for doc in documents):
                return "Parent certificate found in documents"
            else:
                return "No parent tribal certificate found in documents or applicant data"
        
        elif rule_id == "birth_certificate_subcast":
            birth_place = applicant.get('birth_place', '')
            location_match = fuzzy_results.get('location_match', {})
            if location_match.get('match') and location_match.get('matched_area'):
                return f"Birth certificate verified for {birth_place} → matches {location_match['matched_area']} (similarity: {location_match.get('similarity', 0)}%)"
            else:
                return f"Birth location {birth_place} not in designated tribal areas"
        
        elif rule_id == "school_record_consistency":
            school_docs = [d for d in documents if 'school' in d.get('summary', '').lower()]
            if school_docs:
                return f"School records found: {len(school_docs)} documents"
            else:
                return "No school leaving certificate or records found"
        
        elif rule_id == "traditional_occupation":
            occupation_match = fuzzy_results.get('occupation_match', {})
            if occupation_match.get('match') and occupation_match.get('matched_occupation'):
                family_occ = applicant.get('family_occupation', '')
                return f"Occupation '{family_occ}' matches traditional '{occupation_match['matched_occupation']}' (similarity: {occupation_match.get('similarity', 0)}%)"
            else:
                return "No traditional occupation match found"
        
        elif rule_id == "language_proficiency":
            language_match = fuzzy_results.get('language_match', {})
            if language_match.get('match') and language_match.get('matched_language'):
                mother_tongue = applicant.get('mother_tongue', '')
                return f"Language '{mother_tongue}' matches tribal '{language_match['matched_language']}' (similarity: {language_match.get('similarity', 0)}%)"
            else:
                return "No tribal language match found"
        
        else:
            # Generic evidence for other rules
            similarity = chromadb_match.get('similarity', 0)
            if passed:
                if fuzzy_score > 0:
                    return f"Evidence found - ChromaDB similarity: {similarity:.1%}, FuzzySearch score: {fuzzy_score:.1%}"
                else:
                    return f"Evidence found with {similarity:.1%} similarity to requirements"
            else:
                return f"Insufficient evidence - ChromaDB: {similarity:.1%}, FuzzySearch: {fuzzy_score:.1%}"
    
    def _find_supporting_documents(self, rule_id: str, applicant_profile: Dict[str, Any]) -> List[str]:
        """Find document IDs that support a specific rule"""
        documents = applicant_profile.get('documents', [])
        supporting_docs = []
        
        keywords_map = {
            "parent_tribal_certificate": ["parent", "father", "certificate", "tribal"],
            "birth_certificate_subcast": ["birth", "certificate"],
            "school_record_consistency": ["school", "leaving", "certificate"],
            "community_acceptance": ["community", "elder", "recommendation"],
            "traditional_occupation": ["occupation", "work", "employment"],
            "language_proficiency": ["language", "mother", "tongue"]
        }
        
        keywords = keywords_map.get(rule_id, [])
        
        for doc in documents:
            summary = doc.get('summary', '').lower()
            ocr_text = doc.get('ocr_text', '').lower()
            
            if any(keyword in summary or keyword in ocr_text for keyword in keywords):
                supporting_docs.append(doc.get('doc_id', ''))
        
        return supporting_docs
    
    def _generate_fallback_summary(self, evaluation_report: Dict[str, Any]) -> str:
        """Generate fallback summary when LLM is not available"""
        applicant_id = evaluation_report.get('applicant_id', 'Unknown')
        claimed_subcast = evaluation_report.get('claimed_subcast', 'Unknown')
        percentage = evaluation_report.get('scores', {}).get('final_percentage', 0)
        decision = evaluation_report.get('recommendation', {}).get('decision', 'UNKNOWN')
        
        failed_rules = len([r for r in evaluation_report.get('rule_evaluations', []) if not r.get('passed', False)])
        total_rules = len(evaluation_report.get('rule_evaluations', []))
        
        return (f"Application {applicant_id} evaluated for {claimed_subcast} subcast eligibility using hybrid ChromaDB and FuzzySearch analysis. "
                f"Final score: {percentage}% with {failed_rules} of {total_rules} rules failed. "
                f"Recommendation: {decision}.")
    
    def health_check(self) -> Dict[str, Any]:
        """Check health of all services"""
        return {
            "chromadb": self.chromadb_service.health_check(),
            "fuzzysearch": self.fuzzysearch_service.health_check(),
            "llm_service": self.llm_service.health_check(),
            "legal_precedent_service": self.legal_precedent_service.health_check(),
            "caste_detection_service": self.caste_detector.health_check(), # Assuming CasteDetectionService has a health_check
            "hybrid_matcher": self.is_initialized
        }