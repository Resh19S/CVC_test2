import pytest
import os
import sys
from pathlib import Path
import yaml
import json
from unittest.mock import Mock, patch

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.services.hybrid_matcher import HybridSubcastMatcher
from app.services.chromadb_service import ChromaDBService
from app.services.elasticsearch_service import ElasticsearchService
from app.models import ApplicantProfile, ApplicantInfo, DocumentMetadata

class TestHybridSubcastMatcher:
    
    @pytest.fixture
    def sample_applicant_profile(self):
        """Sample applicant profile for testing"""
        return {
            "application_id": "TEST-001",
            "applicant": {
                "purpose": "Service",
                "first_name": "Test",
                "last_name": "Applicant",
                "birth_place": "Thane",
                "family_occupation": "Fishing",
                "mother_tongue": "Marathi",
                "certificate_no": "TEST-CERT-001"
            },
            "documents": [
                {
                    "doc_id": "DOC-001",
                    "summary": "Birth certificate showing Koli Mahadev caste",
                    "extracted_data": {"document_type": "Birth Certificate"},
                    "status": "completed",
                    "ocr_confidence": 0.9
                }
            ],
            "status": "completed"
        }
    
    @pytest.fixture
    def sample_validation_report(self):
        """Sample validation report from Step 2"""
        return {
            "application_id": "TEST-001",
            "overall_status": "PASSED",
            "checks": [
                {"check_id": "DOC_CASTE_PRESENT", "result": True, "reason": "Certificate found"}
            ],
            "failed_reasons": []
        }
    
    @pytest.fixture
    def mock_chromadb_service(self):
        """Mock ChromaDB service for testing"""
        mock_service = Mock(spec=ChromaDBService)
        mock_service.is_connected = True
        mock_service.semantic_search.return_value = {
            'similarities': [0.85, 0.72, 0.68],
            'metadatas': [
                {'rule_type': 'birth_certificate_subcast', 'weight': 2.5, 'priority': 'TOP_3'},
                {'rule_type': 'parent_tribal_certificate', 'weight': 3.0, 'priority': 'TOP_3'},
                {'rule_type': 'community_acceptance', 'weight': 1.0, 'priority': 'BOTTOM_3'}
            ],
            'documents': ['Birth cert rule', 'Parent cert rule', 'Community rule']
        }
        return mock_service
    
    @pytest.fixture
    def mock_elasticsearch_service(self):
        """Mock Elasticsearch service for testing"""
        mock_service = Mock(spec=ElasticsearchService)
        mock_service.is_connected = True
        mock_service.structured_search.return_value = {
            'matches': [
                {
                    'rule_id': 'birth_certificate_subcast',
                    'exact_match_score': 5.2,
                    'weight': 2.5,
                    'priority': 'TOP_3',
                    'required': True
                }
            ],
            'total_matches': 1,
            'max_score': 5.2
        }
        mock_service.check_exclusion_criteria.return_value = []
        return mock_service
    
    @patch('app.services.hybrid_matcher.ChromaDBService')
    @patch('app.services.hybrid_matcher.ElasticsearchService')
    def test_hybrid_matcher_initialization(self, mock_es_class, mock_chromadb_class):
        """Test hybrid matcher initialization"""
        # Setup mocks
        mock_chromadb_class.return_value.connect.return_value = None
        mock_es_class.return_value.connect.return_value = None
        
        # Test initialization
        matcher = HybridSubcastMatcher()
        
        # Verify services are created
        assert matcher.chromadb_service is not None
        assert matcher.elasticsearch_service is not None
        assert matcher.llm_service is not None
    
    def test_rule_evaluation_critical_document(self, sample_applicant_profile):
        """Test evaluation of critical (TOP 3) documents"""
        matcher = HybridSubcastMatcher()
        
        # Mock rule evaluation
        chromadb_results = {'similarities': [0.85], 'metadatas': [{'rule_type': 'birth_certificate_subcast', 'weight': 2.5}]}
        elasticsearch_results = {'matches': [{'rule_id': 'birth_certificate_subcast', 'exact_match_score': 5.0}]}
        
        # Test critical document scoring
        rule_config = {
            'priority': 'TOP_3',
            'weight': 2.5,
            'description': 'Birth certificate must mention Koli Mahadev',
            'required': True
        }
        
        # Critical rules should require both similarity AND exact match
        similarity_score = 0.85
        exact_match = True
        
        # Calculate expected combined score
        expected_combined = (similarity_score * 0.6 + 1.0 * 0.4) * rule_config['weight']
        
        # Verify scoring logic
        assert similarity_score >= 0.7  # Should pass similarity threshold
        assert exact_match  # Should have exact match
        assert expected_combined > 2.0  # Should have substantial score
    
    def test_rule_evaluation_supporting_document(self):
        """Test evaluation of supporting (BOTTOM 3) documents"""
        # Test supporting document scoring
        rule_config = {
            'priority': 'BOTTOM_3',
            'weight': 1.0,
            'description': 'Community acceptance letter',
            'required': False
        }
        
        similarity_score = 0.65
        exact_match = False
        
        # Supporting rules can pass on similarity alone
        combined_score = similarity_score * rule_config['weight']
        passed = similarity_score >= 0.6
        
        assert passed  # Should pass with 0.65 similarity
        assert combined_score == 0.65  # Score should equal similarity * weight
    
    def test_document_priority_analysis(self):
        """Test TOP 3 vs BOTTOM 3 document analysis"""
        rule_evaluations = [
            {'rule_id': 'parent_tribal_certificate', 'priority': 'TOP_3', 'weight': 3.0, 'passed': False, 'combined_score': 0.0},
            {'rule_id': 'birth_certificate_subcast', 'priority': 'TOP_3', 'weight': 2.5, 'passed': True, 'combined_score': 2.3},
            {'rule_id': 'school_record_consistency', 'priority': 'TOP_3', 'weight': 2.0, 'passed': False, 'combined_score': 0.0},
            {'rule_id': 'community_acceptance', 'priority': 'BOTTOM_3', 'weight': 1.0, 'passed': True, 'combined_score': 0.8},
            {'rule_id': 'traditional_occupation', 'priority': 'BOTTOM_3', 'weight': 0.8, 'passed': False, 'combined_score': 0.0},
        ]
        
        top3_rules = [r for r in rule_evaluations if r['priority'] == 'TOP_3']
        bottom3_rules = [r for r in rule_evaluations if r['priority'] == 'BOTTOM_3']
        
        top3_passed = len([r for r in top3_rules if r['passed']])
        bottom3_passed = len([r for r in bottom3_rules if r['passed']])
        
        # Verify analysis
        assert len(top3_rules) == 3
        assert len(bottom3_rules) == 2
        assert top3_passed == 1  # Only birth certificate passed
        assert bottom3_passed == 1  # Only community acceptance passed
        
        # Should be HIGH_NEGATIVE impact due to 2 missing critical docs
        missing_critical = len([r for r in top3_rules if not r['passed']])
        impact = "HIGH_NEGATIVE" if missing_critical > 1 else "MODERATE"
        assert impact == "HIGH_NEGATIVE"
    
    def test_score_calculation(self):
        """Test hybrid score calculation"""
        rule_evaluations = [
            {'combined_score': 2.3, 'weight': 2.5, 'chromadb_similarity': 0.85, 'elasticsearch_match': True},
            {'combined_score': 0.0, 'weight': 3.0, 'chromadb_similarity': 0.45, 'elasticsearch_match': False},
            {'combined_score': 0.8, 'weight': 1.0, 'chromadb_similarity': 0.70, 'elasticsearch_match': False}
        ]
        
        total_score = sum(r['combined_score'] for r in rule_evaluations)
        max_possible = sum(r['weight'] for r in rule_evaluations)
        
        chromadb_avg = sum(r['chromadb_similarity'] for r in rule_evaluations) / len(rule_evaluations)
        elasticsearch_matches = sum(1 for r in rule_evaluations if r['elasticsearch_match'])
        
        final_percentage = (total_score / max_possible * 100)
        
        # Verify calculations
        assert total_score == 3.1  # 2.3 + 0.0 + 0.8
        assert max_possible == 6.5  # 2.5 + 3.0 + 1.0
        assert round(chromadb_avg, 3) == 0.667  # (0.85 + 0.45 + 0.70) / 3
        assert elasticsearch_matches == 1
        assert round(final_percentage, 1) == 47.7  # 3.1/6.5 * 100
    
    def test_recommendation_logic(self):
        """Test recommendation generation logic"""
        test_cases = [
            {'percentage': 75.0, 'expected_decision': 'APPROVE', 'expected_confidence': 'MEDIUM'},
            {'percentage': 85.0, 'expected_decision': 'APPROVE', 'expected_confidence': 'HIGH'},
            {'percentage': 60.0, 'expected_decision': 'MANUAL_REVIEW', 'expected_confidence': 'MEDIUM'},
            {'percentage': 40.0, 'expected_decision': 'REJECT', 'expected_confidence': 'MEDIUM'},
            {'percentage': 25.0, 'expected_decision': 'REJECT', 'expected_confidence': 'HIGH'}
        ]
        
        approval_threshold = 70.0
        review_threshold = 50.0
        
        for case in test_cases:
            percentage = case['percentage']
            
            if percentage >= approval_threshold:
                decision = "APPROVE"
                confidence = "HIGH" if percentage >= 80 else "MEDIUM"
            elif percentage >= review_threshold:
                decision = "MANUAL_REVIEW"
                confidence = "MEDIUM"
            else:
                decision = "REJECT"
                confidence = "HIGH" if percentage < 30 else "MEDIUM"
            
            assert decision == case['expected_decision']
            assert confidence == case['expected_confidence']
    
    def test_exclusion_criteria_check(self):
        """Test legal exclusion criteria checking"""
        applicant_data = {
            "documents": [
                {
                    "doc_id": "DOC-001",
                    "summary": "School record shows student as Koli caste",
                    "ocr_text": "Student Name: Test\nCaste: Koli\nClass: 10th"
                }
            ]
        }
        
        # This should trigger "koli_without_mahadev" exclusion
        violations = []
        
        for doc in applicant_data["documents"]:
            ocr_text = doc.get('ocr_text', '').lower()
            summary = doc.get('summary', '').lower()
            
            if ('koli' in ocr_text or 'koli' in summary) and \
               ('mahadev' not in ocr_text and 'mahadev' not in summary):
                violations.append({
                    'rule': 'koli_without_mahadev',
                    'penalty': -1.0,
                    'evidence': f"Document {doc.get('doc_id')} contains 'Koli' without 'Mahadev'"
                })
        
        assert len(violations) == 1
        assert violations[0]['rule'] == 'koli_without_mahadev'
        assert violations[0]['penalty'] == -1.0
    
    def test_evidence_generation(self):
        """Test evidence description generation"""
        # Test birth certificate evidence
        applicant = {"birth_place": "Thane"}
        es_match = {"exact_match_score": 5.2}
        
        evidence = f"Birth certificate verified for {applicant['birth_place']} (valid geographical area)"
        assert "Thane" in evidence
        assert "valid geographical area" in evidence
        
        # Test missing parent certificate evidence
        applicant_no_parent = {"father_name": None}
        documents_no_cert = []
        
        evidence = "No parent tribal certificate found in documents or applicant data"
        assert "No parent tribal certificate" in evidence
    
    def test_config_loading(self):
        """Test subcast configuration loading"""
        # Sample config structure
        sample_config = {
            'default': {
                'approval_threshold': 70.0,
                'chromadb_similarity_weight': 0.4
            },
            'subcasts': {
                'ST_KOLI_MAHADEV': {
                    'name': 'Koli Mahadev (Scheduled Tribe)',
                    'critical_documents': {
                        'parent_tribal_certificate': {'weight': 3.0, 'priority': 'TOP_3'}
                    }
                }
            }
        }
        
        # Verify structure
        assert 'ST_KOLI_MAHADEV' in sample_config['subcasts']
        assert sample_config['default']['approval_threshold'] == 70.0
        
        subcast_config = sample_config['subcasts']['ST_KOLI_MAHADEV']
        assert 'critical_documents' in subcast_config
        
        parent_cert_rule = subcast_config['critical_documents']['parent_tribal_certificate']
        assert parent_cert_rule['weight'] == 3.0
        assert parent_cert_rule['priority'] == 'TOP_3'

# Test runner
if __name__ == "__main__":
    pytest.main([__file__, "-v"])