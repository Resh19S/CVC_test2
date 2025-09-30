#!/usr/bin/env python3
"""
Integration test script for complete Step 1 → Step 2 → Step 3 pipeline
Tests the full workflow from ApplicantProfile to Subcast Evaluation
"""
import json
import os
import sys
import requests
import time
from pathlib import Path
from datetime import datetime

# Add app to path
sys.path.insert(0, str(Path(__file__).parent))

from app.models import ApplicantProfile, SubcastEvaluationRequest
from app.services.hybrid_matcher import HybridSubcastMatcher
from app.services.chromadb_service import ChromaDBService
from app.services.elasticsearch_service import ElasticsearchService

def test_step1_to_step3_integration():
    """Test complete integration from Step 1 outputs through Step 3 evaluation"""
    
    print("🚀 eTribe Validity - Complete Pipeline Integration Test")
    print("=" * 70)
    
    # Test data preparation
    test_cases = [
        {
            "app_id": "APP-2025-001",
            "claimed_subcast": "ST_KOLI_MAHADEV",
            "step1_file": "../step1_build/APP-2025-001_complete.json",
            "step2_file": "../step2_build/APP-2025-001_precheck_report.json",
            "expected_decision": "MANUAL_REVIEW",  # Missing critical docs
            "expected_score_range": (50, 70)
        },
        {
            "app_id": "APP-2025-002", 
            "claimed_subcast": "ST_BHIL_GUJARATI",
            "step1_file": "../step1_build/APP-2025-002_complete.json",
            "step2_file": "../step2_build/APP-2025-002_precheck_report.json", 
            "expected_decision": "APPROVE",  # Better documentation
            "expected_score_range": (70, 85)
        },
        {
            "app_id": "APP-2025-003",
            "claimed_subcast": "SC_MAHAR_MAHARASHTRA",
            "step1_file": "../step1_build/APP-2025-003_complete.json", 
            "step2_file": "../step2_build/APP-2025-003_precheck_report.json",
            "expected_decision": "REJECT",  # Poor quality docs
            "expected_score_range": (20, 50)
        }
    ]
    
    # Initialize services
    print("1. Initializing Services")
    print("-" * 30)
    
    try:
        matcher = HybridSubcastMatcher()
        matcher.initialize()
        print("   ✅ HybridSubcastMatcher initialized")
    except Exception as e:
        print(f"   ❌ Service initialization failed: {e}")
        return False
    
    # Check service health
    health = matcher.health_check()
    print("   Service Health:")
    for service, status in health.items():
        status_icon = "✅" if status else "❌"
        print(f"     {status_icon} {service}: {'OK' if status else 'Failed'}")
    
    if not all(health.values()):
        print("   ❌ Some services are unhealthy - aborting integration test")
        return False
    
    print()
    
    # Process each test case
    print("2. Processing Test Cases")
    print("-" * 30)
    
    results = []
    
    for i, case in enumerate(test_cases, 1):
        print(f"   Test Case {i}: {case['app_id']} → {case['claimed_subcast']}")
        
        try:
            # Load Step 1 data
            step1_path = Path(case['step1_file'])
            if not step1_path.exists():
                print(f"     ❌ Step 1 file missing: {case['step1_file']}")
                continue
                
            with open(step1_path, 'r') as f:
                applicant_profile = json.load(f)
            
            print(f"     📄 Step 1 data loaded: {len(applicant_profile.get('documents', []))} documents")
            
            # Load Step 2 data  
            step2_path = Path(case['step2_file'])
            if not step2_path.exists():
                print(f"     ❌ Step 2 file missing: {case['step2_file']}")
                continue
                
            with open(step2_path, 'r') as f:
                step2_data = json.load(f)
                validation_report = step2_data.get('precheck_report', step2_data)
            
            step2_status = validation_report.get('overall_status', 'UNKNOWN')
            failed_checks = len(validation_report.get('failed_reasons', []))
            print(f"     🔍 Step 2 validation: {step2_status} ({failed_checks} failed checks)")
            
            # Run Step 3 evaluation
            print(f"     🧠 Running hybrid evaluation...")
            start_time = time.time()
            
            evaluation_result = matcher.evaluate_applicant(
                applicant_profile=applicant_profile,
                validation_report=validation_report, 
                claimed_subcast=case['claimed_subcast']
            )
            
            processing_time = time.time() - start_time
            print(f"     ⏱️  Processing time: {processing_time:.2f} seconds")
            
            # Extract results
            report = evaluation_result['subcast_evaluation_report']
            admin_summary = evaluation_result['admin_decision_summary']
            
            scores = report['scores']
            recommendation = report['recommendation']
            
            # Display results
            percentage = scores['final_percentage']
            decision = recommendation['decision']
            confidence = recommendation['confidence']
            
            print(f"     📊 Final Score: {percentage}%")
            print(f"     🎯 Decision: {decision} (Confidence: {confidence})")
            print(f"     📈 Score Breakdown:")
            print(f"        ChromaDB Similarity: {scores['chromadb_similarity']:.3f}")
            print(f"        Elasticsearch Match: {scores['elasticsearch_exact']:.3f}")
            print(f"        Document Priority: {scores['document_priority']:.3f}")
            
            # Document analysis
            doc_analysis = report['document_priority_analysis']
            top3 = doc_analysis['top_3_critical']
            bottom3 = doc_analysis['bottom_3_supporting']
            
            print(f"     📋 Document Analysis:")
            print(f"        Critical (TOP 3): {top3['present']}/{top3['present']+top3['missing']} present")
            print(f"        Supporting (BOTTOM 3): {bottom3['present']} present")
            
            # Rule evaluations summary
            rule_evals = report['rule_evaluations']
            passed_rules = len([r for r in rule_evals if r['passed']])
            total_rules = len(rule_evals)
            print(f"     ✅ Rules Passed: {passed_rules}/{total_rules}")
            
            # Validate against expectations
            expected_decision = case['expected_decision']
            expected_range = case['expected_score_range']
            
            decision_match = decision == expected_decision
            score_in_range = expected_range[0] <= percentage <= expected_range[1]
            
            if decision_match and score_in_range:
                print(f"     ✅ Results match expectations")
            else:
                print(f"     ⚠️  Results differ from expectations:")
                if not decision_match:
                    print(f"        Expected decision: {expected_decision}, Got: {decision}")
                if not score_in_range:
                    print(f"        Expected score: {expected_range}, Got: {percentage}%")
            
            # Save detailed results
            output_file = f"{case['app_id']}_subcast_report.json"
            with open(output_file, 'w') as f:
                json.dump(evaluation_result, f, indent=2)
            print(f"     💾 Detailed report saved: {output_file}")
            
            # Store results
            results.append({
                'app_id': case['app_id'],
                'subcast': case['claimed_subcast'],
                'score': percentage,
                'decision': decision,
                'confidence': confidence,
                'processing_time': processing_time,
                'critical_docs': f"{top3['present']}/{top3['present']+top3['missing']}",
                'rules_passed': f"{passed_rules}/{total_rules}",
                'decision_match': decision_match,
                'score_in_range': score_in_range,
                'output_file': output_file
            })
            
        except Exception as e:
            print(f"     ❌ Processing failed: {str(e)}")
            import traceback
            traceback.print_exc()
        
        print()
    
    # Integration test summary
    print("3. Integration Test Summary")
    print("-" * 30)
    
    if results:
        print(f"   Applications Processed: {len(results)}")
        print(f"   Average Processing Time: {sum(r['processing_time'] for r in results)/len(results):.2f} seconds")
        
        successful_predictions = sum(1 for r in results if r['decision_match'] and r['score_in_range'])
        print(f"   Prediction Accuracy: {successful_predictions}/{len(results)} ({successful_predictions/len(results)*100:.1f}%)")
        
        print(f"\n   Detailed Results:")
        for result in results:
            decision_icon = "✅" if result['decision'] == "APPROVE" else "⚠️" if result['decision'] == "MANUAL_REVIEW" else "❌"
            accuracy_icon = "🎯" if result['decision_match'] and result['score_in_range'] else "🔄"
            
            print(f"     {decision_icon} {result['subcast']}: {result['score']}% - {result['decision']}")
            print(f"        {accuracy_icon} Confidence: {result['confidence']}, Rules: {result['rules_passed']}")
            print(f"        📄 Critical Docs: {result['critical_docs']}, Time: {result['processing_time']:.2f}s")
    else:
        print("   ❌ No applications processed successfully")
    
    return len(results) > 0 and all(r['decision_match'] for r in results)

def test_api_integration():
    """Test Step 3 API with real data"""
    
    print("\n🌐 API Integration Test")
    print("=" * 70)
    
    base_url = "http://127.0.0.1:8002"
    
    # Check if API is running
    try:
        response = requests.get(f"{base_url}/health", timeout=5)
        if response.status_code != 200:
            print(f"   ❌ API not healthy: {response.status_code}")
            return False
        print(f"   ✅ API is healthy and running")
    except requests.exceptions.RequestException:
        print(f"   ❌ API not accessible at {base_url}")
        print(f"   💡 Start the API with: uvicorn app.main:app --port 8002")
        return False
    
    # Test with sample data
    sample_request = {
        "applicant_profile": {
            "application_id": "TEST-API-001",
            "applicant": {
                "purpose": "Service", 
                "first_name": "Test",
                "last_name": "Applicant",
                "birth_place": "Thane",
                "family_occupation": "Fishing",
                "mother_tongue": "Marathi"
            },
            "documents": [
                {
                    "doc_id": "TEST-DOC-001",
                    "summary": "Birth certificate showing Koli Mahadev caste",
                    "extracted_data": {"document_type": "Birth Certificate"},
                    "ocr_confidence": 0.85
                }
            ]
        },
        "validation_report": {
            "application_id": "TEST-API-001",
            "overall_status": "PASSED",
            "checks": [{"check_id": "DOC_CASTE_PRESENT", "result": True}],
            "failed_reasons": []
        },
        "claimed_subcast": "ST_KOLI_MAHADEV"
    }
    
    try:
        print(f"   🧪 Testing API evaluation endpoint...")
        response = requests.post(
            f"{base_url}/subcast/evaluate",
            json=sample_request,
            headers={"Content-Type": "application/json"},
            timeout=30
        )
        
        if response.status_code == 200:
            result = response.json()
            report = result['subcast_evaluation_report']
            
            print(f"   ✅ API evaluation successful")
            print(f"      Score: {report['scores']['final_percentage']}%")
            print(f"      Decision: {report['recommendation']['decision']}")
            print(f"      Processing Method: {report['evaluation_method']}")
            return True
        else:
            print(f"   ❌ API evaluation failed: {response.status_code}")
            print(f"      Error: {response.text}")
            return False
            
    except Exception as e:
        print(f"   ❌ API test failed: {e}")
        return False

def test_database_integration():
    """Test ChromaDB and Elasticsearch integration"""
    
    print("\n🗄️ Database Integration Test")
    print("=" * 70)
    
    try:
        # Test ChromaDB
        print("   Testing ChromaDB Integration:")
        chromadb_service = ChromaDBService(
            host=os.getenv("CHROMADB_HOST", "localhost"),
            port=int(os.getenv("CHROMADB_PORT", "8000"))
        )
        
        chromadb_service.connect()
        stats = chromadb_service.get_collection_stats()
        
        if stats.get('connected'):
            print(f"     ✅ ChromaDB: {stats['total_documents']} embeddings loaded")
            
            # Test search
            test_desc = "Applicant from Maharashtra with Koli Mahadev background"
            results = chromadb_service.semantic_search(test_desc, "ST_KOLI_MAHADEV", n_results=3)
            
            if results.get('similarities'):
                print(f"     🔍 Search test: {len(results['similarities'])} results")
                print(f"         Top similarity: {max(results['similarities']):.3f}")
            else:
                print(f"     ⚠️  No search results returned")
        else:
            print(f"     ❌ ChromaDB connection failed")
            
    except Exception as e:
        print(f"     ❌ ChromaDB test failed: {e}")
    
    try:
        # Test Elasticsearch
        print("   Testing Elasticsearch Integration:")
        es_service = ElasticsearchService(
            url=os.getenv("ELASTICSEARCH_URL", "http://localhost:9200")
        )
        
        es_service.connect()
        stats = es_service.get_index_stats()
        
        if stats.get('connected'):
            print(f"     ✅ Elasticsearch: {stats['total_documents']} documents indexed")
            
            # Test search
            test_applicant = {
                "applicant": {
                    "birth_place": "Thane",
                    "family_occupation": "Fishing"
                },
                "documents": []
            }
            
            results = es_service.structured_search(test_applicant, "ST_KOLI_MAHADEV")
            print(f"     🔍 Search test: {results.get('total_matches', 0)} matches")
            
        else:
            print(f"     ❌ Elasticsearch connection failed")
            
    except Exception as e:
        print(f"     ❌ Elasticsearch test failed: {e}")

def main():
    """Run complete integration test suite"""
    
    print("🧪 eTribe Step 3 - Complete Integration Test Suite")
    print("=" * 70)
    print(f"Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()
    
    # Run all tests
    tests = [
        ("Database Integration", test_database_integration),
        ("Service Integration", test_step1_to_step3_integration),
        ("API Integration", test_api_integration)
    ]
    
    results = {}
    
    for test_name, test_func in tests:
        print(f"Running {test_name}...")
        try:
            result = test_func()
            results[test_name] = result
            status = "PASSED" if result else "FAILED"
            print(f"✅ {test_name}: {status}")
        except Exception as e:
            print(f"❌ {test_name}: FAILED - {e}")
            results[test_name] = False
        print()
    
    # Final summary
    print("🎯 Integration Test Summary")
    print("=" * 70)
    
    passed_tests = sum(1 for result in results.values() if result)
    total_tests = len(results)
    
    print(f"Tests Passed: {passed_tests}/{total_tests}")
    
    for test_name, result in results.items():
        status_icon = "✅" if result else "❌"
        print(f"  {status_icon} {test_name}")
    
    if passed_tests == total_tests:
        print(f"\n🎉 All integration tests passed!")
        print(f"✅ Step 3 is ready for production use")
    else:
        print(f"\n⚠️  Some tests failed - review logs above")
        print(f"🔧 Fix issues before production deployment")
    
    print(f"\nCompleted at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    return passed_tests == total_tests

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)