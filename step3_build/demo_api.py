#!/usr/bin/env python3
"""
API Demo script for Step 3 Subcast Rule Matching
Demonstrates complete integration with Step 1 & Step 2 outputs
"""
import json
import requests
import time
from pathlib import Path
import os
from typing import Dict, Any

def demo_step3_api():
    """Demonstrate Step 3 API with real data from Steps 1 & 2"""
    
    base_url = "http://127.0.0.1:8002"
    
    print("🚀 eTribe Validity Step 3 - Subcast Rule Matching API Demo")
    print("=" * 60)
    
    # 1. Health Check
    print("1. Health Check")
    print("-" * 30)
    
    health = {}
    try:
        response = requests.get(f"{base_url}/health")
        health = response.json()
        print(f"   Status: {health['status']}")
        print(f"   Services:")
        for service, status in health['services'].items():
            status_icon = "✅" if status else "❌"
            print(f"     {status_icon} {service}: {'OK' if status else 'Failed'}")
    except Exception as e:
        print(f"   ❌ Health check failed: {e}")
        return
    
    print()
    
    # 2. Available Subcasts
    print("2. Available Subcasts")
    print("-" * 30)
    
    try:
        response = requests.get(f"{base_url}/subcast/rules")
        subcasts = response.json()
        
        print(f"   Total Subcasts Available: {subcasts['total_count']}")
        for subcast_id, info in subcasts['available_subcasts'].items():
            print(f"   📋 {subcast_id}:")
            print(f"      Name: {info['name']}")
            print(f"      State: {info['state']}")
            print(f"      Category: {info['category']}")
            print(f"      Critical Docs: {info['critical_documents']}")
            print(f"      Supporting Docs: {info['supporting_documents']}")
    except Exception as e:
        print(f"   ❌ Failed to get subcasts: {e}")
    
    print()
    
    # 3. Database Statistics
    print("3. Database Statistics")
    print("-" * 30)
    
    try:
        response = requests.get(f"{base_url}/database/stats")
        stats = response.json()
        
        print(f"   ChromaDB:")
        chromadb_stats = stats.get('chromadb', {})
        if chromadb_stats.get('connected'):
            print(f"     ✅ Connected: {chromadb_stats['total_documents']} rule embeddings")
        else:
            print(f"     ❌ Not connected: {chromadb_stats.get('error', 'Unknown error')}")
        
        print(f"   Legal Precedents:")
        legal_stats = stats.get('legal_precedents', {})
        if legal_stats.get('service_initialized'):
            print(f"     ✅ Connected: {legal_stats['total_cases']} court cases across {legal_stats['total_subcasts']} subcasts")
        else:
            print(f"     ❌ Not connected: Legal precedent service not initialized")
    except Exception as e:
        print(f"   ❌ Failed to get database stats: {e}")
    
    print()
    
    # 4. Process Test Cases
    print("4. Processing Test Cases from Steps 1 & 2")
    print("-" * 30)
    
    test_cases = [
        {
            "app_id": "APP-2025-001",
            "claimed_subcast": "ST_KOLI_MAHADEV",
            "step1_file": "../step1_build/APP-2025-001_complete.json",
            "step2_file": "../step2_build/APP-2025-001_precheck_report.json"
        },
        {
            "app_id": "APP-2025-002", 
            "claimed_subcast": "ST_BHIL_GUJARATI",
            "step1_file": "../step1_build/APP-2025-002_complete.json",
            "step2_file": "../step2_build/APP-2025-002_precheck_report.json"
        },
        {
            "app_id": "APP-2025-003",
            "claimed_subcast": "SC_MAHAR_MAHARASHTRA", 
            "step1_file": "../step1_build/APP-2025-003_complete.json",
            "step2_file": "../step2_build/APP-2025-003_precheck_report.json"
        }
    ]
    
    results = []
    
    for case in test_cases:
        print(f"   Processing {case['app_id']} → {case['claimed_subcast']}")
        
        # Check if input files exist, if not create sample data
        step1_path = Path(case['step1_file'])
        step2_path = Path(case['step2_file'])
        
        applicant_profile = {}
        validation_report = {}
        
        if step1_path.exists():
            with open(step1_path, 'r') as f:
                applicant_profile = json.load(f)
        else:
            # Create sample applicant profile
            applicant_profile = {
                "application_id": case['app_id'],
                "applicant": {
                    "first_name": "Test",
                    "last_name": "Applicant",
                    "birth_place": "Thane" if "KOLI" in case['claimed_subcast'] else "Dang",
                    "family_occupation": "Fishing" if "KOLI" in case['claimed_subcast'] else "Agriculture",
                    "father_name": "Test Father"
                },
                "documents": [
                    {"doc_id": "1", "summary": "Birth certificate"},
                    {"doc_id": "2", "summary": "School records"}
                ]
            }
            print(f"     ⚠️ Using sample data (Step 1 file not found)")
            
        if step2_path.exists():
            with open(step2_path, 'r') as f:
                step2_data = json.load(f)
                validation_report = step2_data.get('precheck_report', step2_data)
        else:
            # Create sample validation report
            validation_report = {
                "application_id": case['app_id'],
                "checks": [],
                "overall_status": "passed"
            }
            print(f"     ⚠️ Using sample data (Step 2 file not found)")
        
        try:
            # Prepare Step 3 request
            request_data = {
                "applicant_profile": applicant_profile,
                "validation_report": validation_report,
                "claimed_subcast": case['claimed_subcast']
            }
            
            # Send to Step 3 API
            response = requests.post(
                f"{base_url}/subcast/evaluate",
                json=request_data,
                headers={"Content-Type": "application/json"},
                timeout=30
            )
            
            if response.status_code == 200:
                result = response.json()
                
                # NEW: Handle legal analysis format
                if 'subcast_legal_analysis' in result:
                    legal_analysis = result['subcast_legal_analysis']
                    
                    supporting_count = len(legal_analysis.get('supporting_precedents', []))
                    contradicting_count = len(legal_analysis.get('contradicting_precedents', []))
                    
                    legal_data = legal_analysis.get('legal_analysis', {})
                    probability = legal_data.get('probability_assessment', 'Unknown')
                    strengths_count = len(legal_data.get('current_applicant_strengths', []))
                    weaknesses_count = len(legal_data.get('current_applicant_weaknesses', []))
                    suggestions_count = len(legal_analysis.get('draft_suggestions', []))
                    
                    # Determine status based on probability
                    if "High" in probability:
                        status_icon = "✅"
                        decision = "LIKELY APPROVAL"
                    elif "Medium" in probability:
                        status_icon = "⚠️"
                        decision = "MANUAL REVIEW"
                    else:
                        status_icon = "❌"
                        decision = "LIKELY REJECTION"
                    
                    print(f"     {status_icon} Legal Analysis Complete!")
                    print(f"        Assessment: {probability}")
                    print(f"        Supporting Precedents: {supporting_count}")
                    print(f"        Contradicting Precedents: {contradicting_count}")
                    print(f"        Strengths: {strengths_count}, Weaknesses: {weaknesses_count}")
                    print(f"        Draft Suggestions: {suggestions_count}")
                    
                    # Show top precedent if available
                    if supporting_count > 0:
                        top_precedent = legal_analysis['supporting_precedents'][0]
                        print(f"        Top Case: {top_precedent['case_title']} (Score: {top_precedent['relevance_score']})")
                    
                    # Save result
                    output_file = f"{case['app_id']}_legal_analysis.json"
                    with open(output_file, 'w') as f:
                        json.dump(result, f, indent=2)
                    print(f"        💾 Saved to: {output_file}")
                    
                    results.append({
                        'app_id': case['app_id'],
                        'subcast': case['claimed_subcast'],
                        'probability': probability,
                        'decision': decision,
                        'supporting_precedents': supporting_count,
                        'contradicting_precedents': contradicting_count,
                        'file_saved': output_file
                    })
                
                # OLD: Handle legacy scoring format (if using /subcast/evaluate-old)
                elif 'subcast_evaluation_report' in result:
                    report = result['subcast_evaluation_report']
                    percentage = report['scores']['final_percentage']
                    decision = report['recommendation']['decision']
                    
                    status_icon = "✅" if decision == "APPROVE" else "⚠️" if decision == "MANUAL_REVIEW" else "❌"
                    print(f"     {status_icon} Score: {percentage}% - {decision}")
                    print(f"        Legacy scoring format detected")
                else:
                    print(f"     ❌ Unknown response format")
                    print(f"        Response keys: {list(result.keys())}")
                
            else:
                print(f"     ❌ API Error: {response.status_code}")
                if response.text:
                    try:
                        error_data = response.json()
                        print(f"        Error: {error_data.get('detail', response.text)}")
                    except:
                        print(f"        Error: {response.text[:100]}")
        
        except Exception as e:
            print(f"     ❌ Processing error: {e}")
        
        print()
    
    # 5. Demo Summary
    print("5. Demo Summary")
    print("-" * 30)
    
    if results:
        print(f"   Successfully Processed: {len(results)} applications")
        print(f"   API Endpoint: POST {base_url}/subcast/evaluate")
        print(f"   Response Format: Legal Precedent Analysis")
        
        print(f"\n   Results Summary:")
        for result in results:
            if "LIKELY APPROVAL" in result['decision']:
                decision_icon = "✅"
            elif "MANUAL REVIEW" in result['decision']:
                decision_icon = "⚠️"
            else:
                decision_icon = "❌"
                
            print(f"     {decision_icon} {result['subcast']}: {result['probability']}")
            print(f"        Precedents: {result['supporting_precedents']} supporting, {result['contradicting_precedents']} contradicting")
            print(f"        Output: {result['file_saved']}")
    else:
        print("   ❌ No applications processed successfully")
    
    print(f"\n✅ Step 3 API Demo Completed!")
    return results

def demo_detailed_rule_analysis():
    """Show detailed rule analysis for specific subcast"""
    
    print("\n🔍 Detailed Rule Analysis - ST_KOLI_MAHADEV")
    print("=" * 60)
    
    base_url = "http://127.0.0.1:8002"
    
    try:
        # Get detailed rules for ST_KOLI_MAHADEV
        response = requests.get(f"{base_url}/subcast/rules/ST_KOLI_MAHADEV")
        
        if response.status_code != 200:
            print(f"❌ Failed to get rules: {response.status_code}")
            return
        
        data = response.json()
        config = data['config']
        
        print(f"Subcast: {config['name']}")
        print(f"State: {config['state']}")
        print(f"Category: {config['category']}")
        
        print(f"\nCritical Documents (TOP 3):")
        print("-" * 40)
        for rule_id, rule_data in config.get('critical_documents', {}).items():
            print(f"📋 {rule_id.replace('_', ' ').title()}")
            print(f"   Weight: {rule_data['weight']} (High Priority)")
            print(f"   Required: {rule_data['required']}")
            print(f"   Description: {rule_data['description']}")
            print()
        
        print(f"Supporting Documents (BOTTOM 3):")
        print("-" * 40)
        for rule_id, rule_data in config.get('supporting_documents', {}).items():
            print(f"📄 {rule_id.replace('_', ' ').title()}")
            print(f"   Weight: {rule_data['weight']} (Lower Priority)")
            print(f"   Required: {rule_data['required']}")
            print(f"   Description: {rule_data['description']}")
            print()
        
        print(f"Geographical Areas:")
        areas = config.get('geographical_areas', [])
        print(f"   Valid Districts: {', '.join(areas)}")
        
        print(f"\nExclusion Criteria:")
        exclusions = config.get('exclusion_criteria', [])
        for exc in exclusions:
            print(f"   ⚠️ {exc['description']}")
            print(f"      Penalty: {exc['weight_penalty']} points")
        
    except Exception as e:
        print(f"❌ Rule analysis error: {e}")

def test_api_endpoints():
    """Test various API endpoints"""
    
    print("\n🧪 API Endpoint Testing")
    print("=" * 60)
    
    base_url = "http://127.0.0.1:8002"
    
    endpoints = [
        ("GET", "/health", "Health Check"),
        ("GET", "/subcast/rules", "List Subcasts"),
        ("GET", "/subcast/rules/ST_KOLI_MAHADEV", "Get Specific Rules"),
        ("GET", "/database/stats", "Database Statistics"),
        ("GET", "/legal/precedents/ST_KOLI_MAHADEV", "Legal Precedents")
    ]
    
    for method, endpoint, description in endpoints:
        print(f"Testing {method} {endpoint} - {description}")
        
        try:
            if method == "GET":
                response = requests.get(f"{base_url}{endpoint}")
            
            status_icon = "✅" if response.status_code == 200 else "❌"
            print(f"   {status_icon} Status: {response.status_code}")
            
            if response.status_code == 200:
                data = response.json()
                if isinstance(data, dict):
                    key_count = len(data.keys())
                    print(f"      Response: {key_count} keys in JSON")
                else:
                    print(f"      Response: {type(data)} data")
            else:
                print(f"      Error: {response.text[:100]}")
                
        except Exception as e:
            print(f"   ❌ Request failed: {e}")
        
        print()

if __name__ == "__main__":
    try:

    # Run complete demo
        results = demo_step3_api()
    
    # Show detailed analysis
        demo_detailed_rule_analysis()
    
    # Test API endpoints
        test_api_endpoints()
    
        print(f"\n🎉 Complete Step 3 Demo Finished!")
        print(f"💡 Next steps:")
        print(f"   - Review generated subcast reports")
        print(f"   - Try the interactive API docs at: http://127.0.0.1:8002/docs")
        print(f"   - Test with your own applicant data")
    except Exception as e:
        print(f"Demo failed: {e}")
