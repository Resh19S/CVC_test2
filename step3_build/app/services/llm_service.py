import openai
import os
import logging
import json
from typing import List, Dict, Any, Optional

logger = logging.getLogger(__name__)

class LLMService:
    def __init__(self):
        self.client = None
        self.is_available = False
        self._initialize()
    
    def _initialize(self):
        """Initialize OpenAI client"""
        try:
            api_key = os.getenv("OPENAI_API_KEY")
            if not api_key:
                logger.warning("OPENAI_API_KEY not found - LLM service disabled")
                return
            
            self.client = openai.OpenAI(api_key=api_key)
            self.is_available = True
            logger.info("LLM service initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize LLM service: {str(e)}")
            self.is_available = False
    
    def generate_admin_summary(self, evaluation_report: Dict[str, Any]) -> Optional[str]:
        """Generate human-readable admin summary from evaluation report"""
        if not self.is_available:
            logger.warning("LLM service not available for summary generation")
            return None
        
        try:
            # Extract key information for prompt
            applicant_id = evaluation_report.get('applicant_id', 'Unknown')
            claimed_subcast = evaluation_report.get('claimed_subcast', 'Unknown')
            scores = evaluation_report.get('scores', {})
            percentage = scores.get('final_percentage', 0)
            recommendation = evaluation_report.get('recommendation', {})
            decision = recommendation.get('decision', 'UNKNOWN')
            
            # Get rule evaluations summary
            rule_evaluations = evaluation_report.get('rule_evaluations', [])
            passed_rules = [r for r in rule_evaluations if r.get('passed', False)]
            failed_rules = [r for r in rule_evaluations if not r.get('passed', False)]
            
            # Get document analysis
            doc_analysis = evaluation_report.get('document_priority_analysis', {})
            top3_present = doc_analysis.get('top_3_critical', {}).get('present', 0)
            top3_missing = doc_analysis.get('top_3_critical', {}).get('missing', 0)
            
            prompt = f"""You are an administrative assistant summarizing a tribal/caste certificate validation decision for government officials.

EVALUATION RESULTS:
- Application ID: {applicant_id}
- Claimed Subcast: {claimed_subcast}
- Final Score: {percentage}% eligibility
- Recommendation: {decision}

RULE COMPLIANCE:
- Rules Passed: {len(passed_rules)} out of {len(rule_evaluations)}
- Critical Documents (Top 3): {top3_present} present, {top3_missing} missing
- Key Missing Rules: {[r.get('rule_description', r.get('rule_id')) for r in failed_rules[:3]]}

DOCUMENT EVIDENCE:
- Strongest Evidence: {[r.get('evidence', 'None') for r in passed_rules[:2]]}
- Critical Gaps: {[r.get('evidence', 'None') for r in failed_rules if r.get('priority') == 'TOP_3']}

Generate a clear, professional 2-3 sentence summary for administrative decision-makers. Focus on:
1. Overall eligibility percentage and recommendation
2. Key strengths (what documents/evidence support the claim)
3. Critical weaknesses (what's missing or problematic)

Be factual and objective. Do not add information not provided in the data."""

            response = self.client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "system", "content": "You are a government administrative assistant writing professional summaries for tribal certificate validation decisions."},
                    {"role": "user", "content": prompt}
                ],
                max_tokens=200,
                temperature=0.3
            )
            
            summary = response.choices[0].message.content.strip()
            logger.info(f"Generated admin summary for {applicant_id}")
            return summary
            
        except Exception as e:
            logger.error(f"Failed to generate admin summary: {str(e)}")
            return None
    
    def enhance_rule_evidence(self, rule_evaluation: Dict[str, Any], applicant_context: str) -> str:
        """Enhance rule evidence with LLM analysis"""
        if not self.is_available:
            return rule_evaluation.get('evidence', 'No evidence analysis available')
        
        try:
            rule_desc = rule_evaluation.get('rule_description', '')
            current_evidence = rule_evaluation.get('evidence', '')
            passed = rule_evaluation.get('passed', False)
            
            prompt = f"""Analyze this tribal/caste certificate validation rule:

RULE: {rule_desc}
CURRENT EVIDENCE: {current_evidence}
RULE STATUS: {'PASSED' if passed else 'FAILED'}

APPLICANT CONTEXT:
{applicant_context[:500]}

Provide a clear, factual explanation of why this rule passed or failed based on the available evidence. Be specific about what documents or information support or contradict the rule requirement. Maximum 1-2 sentences."""

            response = self.client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "system", "content": "You are analyzing evidence for government certificate validation rules."},
                    {"role": "user", "content": prompt}
                ],
                max_tokens=100,
                temperature=0.2
            )
            
            enhanced_evidence = response.choices[0].message.content.strip()
            return enhanced_evidence
            
        except Exception as e:
            logger.error(f"Failed to enhance rule evidence: {str(e)}")
            return current_evidence
    
    def analyze_document_relevance(self, document: Dict[str, Any], subcast_rules: List[str]) -> Dict[str, Any]:
        """Analyze how relevant a document is to subcast rules"""
        if not self.is_available:
            return {"relevance_score": 0.5, "analysis": "LLM analysis not available"}
        
        try:
            doc_summary = document.get('summary', '')
            doc_ocr = document.get('ocr_text', '')[:300] if document.get('ocr_text') else ''
            doc_type = document.get('extracted_data', {}).get('document_type', 'Unknown')
            
            prompt = f"""Analyze this document's relevance to subcast/tribal certificate validation:

DOCUMENT TYPE: {doc_type}
DOCUMENT SUMMARY: {doc_summary}
OCR EXCERPT: {doc_ocr}

RELEVANT SUBCAST RULES:
{chr(10).join([f"- {rule}" for rule in subcast_rules[:5]])}

Analyze:
1. How relevant is this document to proving subcast eligibility? (0.0-1.0 score)
2. What specific information does it provide?
3. What might be missing or concerning?

Respond in JSON format:
{{"relevance_score": 0.0-1.0, "key_information": "brief description", "concerns": "any issues or gaps"}}"""

            response = self.client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "system", "content": "You are analyzing documents for tribal certificate validation. Respond only with valid JSON."},
                    {"role": "user", "content": prompt}
                ],
                max_tokens=150,
                temperature=0.2
            )
            
            try:
                analysis = json.loads(response.choices[0].message.content.strip())
                return analysis
            except json.JSONDecodeError:
                return {
                    "relevance_score": 0.5,
                    "key_information": "Could not parse LLM response",
                    "concerns": "Analysis failed"
                }
            
        except Exception as e:
            logger.error(f"Failed to analyze document relevance: {str(e)}")
            return {"relevance_score": 0.5, "analysis": f"Error: {str(e)}"}
    
    def health_check(self) -> bool:
        """Check if LLM service is healthy"""
        if not self.is_available:
            return False
        
        try:
            # Simple test request
            response = self.client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[{"role": "user", "content": "Hello"}],
                max_tokens=5
            )
            return True
        except:
            return False