from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any, Union
from datetime import datetime
from enum import Enum

class RecommendationDecision(str, Enum):
    APPROVE = "APPROVE"
    REJECT = "REJECT"
    MANUAL_REVIEW = "MANUAL_REVIEW"

class DocumentPriority(str, Enum):
    TOP_3 = "TOP_3"
    BOTTOM_3 = "BOTTOM_3"

class ApplicantInfo(BaseModel):
    purpose: str
    first_name: str
    last_name: str
    gender: Optional[str] = None
    mobile: Optional[str] = None
    email: Optional[str] = None
    birth_place: Optional[str] = None
    family_occupation: Optional[str] = None
    mother_tongue: Optional[str] = None
    father_name: Optional[str] = None
    certificate_no: Optional[str] = None
    certificate_date: Optional[str] = None
    claimed_tribe: Optional[str] = None

class ExtractedData(BaseModel):
    document_type: Optional[str] = None
    confidence: Optional[str] = None

class DocumentMetadata(BaseModel):
    doc_id: str
    original_url: Optional[str] = None
    local_path: Optional[str] = None
    file_size_bytes: Optional[int] = None
    mime_type: Optional[str] = None
    ocr_text: Optional[str] = None
    ocr_confidence: Optional[float] = None
    summary: Optional[str] = None
    extracted_data: Optional[ExtractedData] = None
    status: Optional[str] = None
    error_message: Optional[str] = None

class ApplicantProfile(BaseModel):
    application_id: str
    applicant: ApplicantInfo
    documents: List[DocumentMetadata] = []
    status: Optional[str] = None
    processed_at: Optional[str] = None

class PrecheckResult(BaseModel):
    check_id: str
    result: bool
    reason: str

class ValidationReport(BaseModel):
    application_id: str
    checks: List[PrecheckResult]
    overall_status: str
    failed_reasons: List[str]
    precheck_summary: Optional[str] = None
    evaluated_at: Optional[str] = None

class SubcastEvaluationRequest(BaseModel):
    applicant_profile: Dict[str, Any]  # ApplicantProfile as dict
    validation_report: Dict[str, Any]  # ValidationReport as dict
    claimed_subcast: str

# NEW LEGAL ANALYSIS MODELS
class LegalPrecedent(BaseModel):
    case_title: str
    court: str
    date: str  # Format: "YYYY-MM-DD"
    document_url: str  # Your drive links
    relevance_score: float  # 0.0 to 1.0
    key_similarities: Optional[List[str]] = None  # For supporting cases
    key_differences: Optional[List[str]] = None   # For contradicting cases
    outcome: str  # "GRANTED - ST certificate validated" or "REJECTED - Certificate invalidated"

class LegalAnalysis(BaseModel):
    current_applicant_strengths: List[str]
    current_applicant_weaknesses: List[str]
    probability_assessment: str  # "High", "Medium", "Low" with description

class SubcastLegalAnalysis(BaseModel):
    applicant_id: str
    claimed_subcast: str
    
    supporting_precedents: List[LegalPrecedent]
    contradicting_precedents: List[LegalPrecedent]
    
    legal_analysis: LegalAnalysis
    draft_suggestions: List[str]

# NEW RESPONSE MODEL FOR LEGAL ANALYSIS
class SubcastLegalResponse(BaseModel):
    subcast_legal_analysis: SubcastLegalAnalysis
    processed_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat())

# KEEP OLD MODELS FOR BACKWARD COMPATIBILITY
class RuleEvaluation(BaseModel):
    rule_id: str
    rule_description: str
    priority: DocumentPriority
    weight: float
    chromadb_similarity: float
    elasticsearch_match: bool
    combined_score: float
    passed: bool
    evidence: str
    supporting_documents: Optional[List[str]] = []

class DocumentPriorityDetail(BaseModel):
    doc: str
    status: str
    impact: float

class DocumentPriorityAnalysis(BaseModel):
    present: int
    missing: int
    score_impact: str
    details: List[DocumentPriorityDetail]

class DocumentAnalysis(BaseModel):
    top_3_critical: DocumentPriorityAnalysis
    bottom_3_supporting: DocumentPriorityAnalysis

class Scores(BaseModel):
    chromadb_similarity: float
    elasticsearch_exact: float
    document_priority: float
    legal_precedent_penalty: float = 0.0
    raw_score: float
    max_possible: float
    final_percentage: float

class Recommendation(BaseModel):
    decision: RecommendationDecision
    confidence: str
    primary_reason: str
    action_required: Optional[str] = None
    estimated_approval_probability: Optional[float] = None

class SubcastEvaluationReport(BaseModel):
    applicant_id: str
    claimed_subcast: str
    evaluation_timestamp: str
    evaluation_method: str = "hybrid_chromadb_elasticsearch"
    scores: Scores
    rule_evaluations: List[RuleEvaluation] = []
    document_priority_analysis: DocumentAnalysis
    recommendation: Recommendation

class SubcastEvaluationResponse(BaseModel):
    subcast_evaluation_report: SubcastEvaluationReport
    admin_decision_summary: str
    processed_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat())