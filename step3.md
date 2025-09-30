# Subcast Rule Matching & Eligibility Scoring — README

**Subsystem**: Subcast Rule Matching with ChromaDB + Elasticsearch
**Role**: Take validated ApplicantProfile JSON from Step 2 and evaluate against specific subcast eligibility rules using hybrid vector + structured search, returning weighted eligibility scores with admin decision support.

This README explains what to build, how the hybrid matching works, ChromaDB + Elasticsearch integration, subcast rule configuration, example outputs, API contract, error handling, tests, and deployment notes.

## 1. Purpose & high-level behavior

**Input**: Step 2 validation report JSON + claimed subcast ID + original ApplicantProfile JSON from Step 1.

**Output**:
- `subcast_evaluation_report` JSON — detailed rule-by-rule scoring with evidence
- `admin_decision_summary` — LLM-generated human-readable recommendation  
- `document_priority_analysis` — "Top 3" vs "Bottom 3" document assessment

**Behavior**:
1. **ChromaDB Vector Search**: Semantic similarity matching against subcast characteristic embeddings
2. **Elasticsearch Structured Search**: Exact rule matching for geographical, occupational, lineage criteria
3. **Hybrid Scoring**: Combine similarity scores + exact matches with document priority weights
4. **Admin Report**: Generate percentage score with clear approve/reject/review recommendation

**Decision Flow**: 
- Score ≥ 70% → APPROVE
- Score 50-69% → MANUAL_REVIEW  
- Score < 50% → REJECT

## 2. Inputs & expected format

**Input via API**: POST /subcast/evaluate with JSON body containing:

```json
{
  "applicant_profile": { /* Full ApplicantProfile from Step 1 */ },
  "validation_report": { /* PrecheckReport from Step 2 */ },
  "claimed_subcast": "ST_KOLI_MAHADEV"
}
```

**Key fields used by subcast matcher**:
- `applicant.claimed_tribe`, `applicant.birth_place`, `applicant.family_occupation`
- `applicant.mother_tongue`, `applicant.father_name`, `applicant.certificate_no`
- `documents[]` — all document summaries, OCR text, and extracted_data
- `validation_report.checks[]` — Step 2 validation results for document quality

**ChromaDB Collection Structure**:
Each subcast rule stored as embedding with metadata:
```json
{
  "id": "ST_KOLI_MAHADEV_BIRTH_LOCATION",
  "embedding": [0.1, 0.2, ...],  // OpenAI ada-002 embedding
  "document": "Applicant must be born in designated tribal areas of Maharashtra including Thane, Raigad, Mumbai Suburban districts with established Koli Mahadev community presence as per government notification",
  "metadata": {
    "subcast_id": "ST_KOLI_MAHADEV",
    "rule_type": "BIRTH_LOCATION",
    "weight": 2.5,
    "priority": "TOP_3",
    "required": true,
    "legal_precedents": ["Kumari Madhuri Patil case"]
  }
}
```

**Elasticsearch Document Structure**:
```json
{
  "subcast_id": "ST_KOLI_MAHADEV",
  "rule_id": "BIRTH_LOCATION", 
  "rule_type": "geographical",
  "weight": 2.5,
  "priority": "TOP_3",
  "required": true,
  "geographical_areas": ["Thane", "Raigad", "Mumbai Suburban"],
  "validation_logic": "applicant.birth_place in geographical_areas",
  "exclusion_criteria": ["If birth certificate shows only 'Koli' without 'Mahadev'"],
  "legal_references": ["Supreme Court Kumari Madhuri Patil judgment"]
}
```

## 3. Default subcast rules (recommended implementation)

### Rule Categories & Priorities

**TOP 3 (Critical Documents - High Weight)**:
1. **PARENT_TRIBAL_CERTIFICATE** (weight: 3.0)
   - Elasticsearch: Search for parent certificate in documents
   - ChromaDB: Semantic match against "father tribal certificate Koli Mahadev"
   - Evidence: document.summary contains parent certificate OR applicant.father_certificate_no

2. **BIRTH_CERTIFICATE_SUBCAST** (weight: 2.5) 
   - Elasticsearch: Exact match birth_place in geographical_areas
   - ChromaDB: Similarity to "born in tribal area Koli Mahadev community"
   - Evidence: documents[].doc_type="Birth Certificate" AND ocr_text contains "Koli Mahadev"

3. **SCHOOL_RECORD_CONSISTENCY** (weight: 2.0)
   - Elasticsearch: School record document present
   - ChromaDB: Semantic similarity to "school leaving certificate Mahadev Koli caste"
   - Evidence: documents[].summary mentions school records with correct caste

**BOTTOM 3 (Supporting Documents - Lower Weight)**:
4. **COMMUNITY_ACCEPTANCE** (weight: 1.0)
   - ChromaDB: Similarity to "community elder recommendation tribal council"
   - Evidence: documents[].summary contains community letter

5. **TRADITIONAL_OCCUPATION** (weight: 0.8)
   - Elasticsearch: Match family_occupation in traditional_occupations list
   - Evidence: applicant.family_occupation in ["Fishing", "Agriculture", "Traditional crafts"]

6. **LANGUAGE_PROFICIENCY** (weight: 0.5)
   - Elasticsearch: Match mother_tongue in tribal_languages
   - Evidence: applicant.mother_tongue in ["Marathi", "Koli dialect"]

### Legal Precedent Rules
Based on your court documents:
- **Koli vs Koli Mahadev Distinction**: Automatic review if family records show "Koli" without "Mahadev"
- **Family Consistency**: Negative scoring if sibling certificates invalidated
- **School Record Priority**: Historical school records weighted higher than recent documents

## 4. Configuration — subcast_rules.yaml

```yaml
# Subcast rule configuration
default:
  approval_threshold: 70.0
  review_threshold: 50.0
  chromadb_similarity_weight: 0.4
  elasticsearch_exact_weight: 0.4  
  document_priority_weight: 0.2
  enable_legal_precedent_checks: true

subcasts:
  ST_KOLI_MAHADEV:
    name: "Koli Mahadev (Scheduled Tribe)"
    state: "Maharashtra"
    category: "ST"
    notification_reference: "Govt Resolution dated 15-Aug-1960"
    
    critical_documents:  # TOP 3
      parent_tribal_certificate:
        weight: 3.0
        priority: "TOP_3"
        required: true
        description: "Father or mother must have valid ST certificate for Koli Mahadev"
        elasticsearch_query: "documents.doc_type:certificate AND documents.summary:parent"
        chromadb_text: "Parent tribal certificate Koli Mahadev scheduled tribe father mother"
        
      birth_certificate_subcast:
        weight: 2.5
        priority: "TOP_3" 
        required: true
        description: "Birth certificate must specifically mention Koli Mahadev, not just Koli"
        elasticsearch_query: "documents.doc_type:birth_certificate AND applicant.birth_place:geographical_areas"
        chromadb_text: "Birth certificate Koli Mahadev tribal area designated district"
        
      school_record_consistency:
        weight: 2.0
        priority: "TOP_3"
        required: true
        description: "School leaving certificate should show Mahadev Koli consistently"
        elasticsearch_query: "documents.doc_type:school_certificate"
        chromadb_text: "School leaving certificate Mahadev Koli caste entry consistent family"

    supporting_documents:  # BOTTOM 3
      community_acceptance:
        weight: 1.0
        priority: "BOTTOM_3"
        required: false
        description: "Community elder recommendations from tribal council"
        chromadb_text: "Community acceptance letter tribal council elder recommendation"
        
      traditional_occupation:
        weight: 0.8
        priority: "BOTTOM_3"
        required: false
        description: "Family engaged in traditional Koli occupations"
        elasticsearch_query: "applicant.family_occupation:traditional_occupations"
        traditional_occupations: ["Fishing", "Agriculture", "Salt farming", "Traditional crafts"]
        
      language_proficiency:
        weight: 0.5
        priority: "BOTTOM_3"
        required: false
        description: "Proficiency in Marathi or Koli dialect"
        elasticsearch_query: "applicant.mother_tongue:tribal_languages"
        tribal_languages: ["Marathi", "Koli", "Agri"]

    geographical_areas:
      - "Thane"
      - "Raigad" 
      - "Mumbai Suburban"
      - "Palghar"

    exclusion_criteria:
      - rule: "koli_without_mahadev"
        description: "If any family record shows 'Koli' without 'Mahadev'"
        action: "manual_review"
        weight_penalty: -1.0
        
      - rule: "sibling_certificate_invalidated"
        description: "If sibling's certificate was invalidated by committee"
        action: "negative_evidence"
        weight_penalty: -0.5

    legal_precedents:
      - case: "Kumari Madhuri Patil vs Additional Commissioner"
        ruling: "Koli and Mahadeo Koli are distinct communities"
        impact: "Requires explicit 'Mahadev' mention in all documents"
        
  ST_BHIL_GUJARATI:
    name: "Bhil (Gujarati)"
    state: "Gujarat"
    # ... similar structure for other subcasts
```

## 5. API contract

### POST /subcast/evaluate

**Request Body**: Complete Step 1 + Step 2 data with claimed subcast

**Response Body**: Detailed subcast evaluation report

**Response Example**:
```json
{
  "subcast_evaluation_report": {
    "applicant_id": "APP-2025-001",
    "claimed_subcast": "ST_KOLI_MAHADEV",
    "evaluation_timestamp": "2025-09-10T14:30:00Z",
    "evaluation_method": "hybrid_chromadb_elasticsearch",
    
    "scores": {
      "chromadb_similarity": 0.73,
      "elasticsearch_exact": 0.45,
      "document_priority": 0.60,
      "legal_precedent_penalty": -0.5,
      "raw_score": 6.8,
      "max_possible": 10.0,
      "final_percentage": 63.0
    },
    
    "rule_evaluations": [
      {
        "rule_id": "parent_tribal_certificate",
        "rule_description": "Father or mother must have valid ST certificate",
        "priority": "TOP_3",
        "weight": 3.0,
        "chromadb_similarity": 0.23,
        "elasticsearch_match": false,
        "combined_score": 0.0,
        "passed": false,
        "evidence": "No parent certificate found in documents or applicant data",
        "recommendation": "Request father's tribal certificate"
      },
      {
        "rule_id": "birth_certificate_subcast", 
        "rule_description": "Birth certificate must mention Koli Mahadev",
        "priority": "TOP_3",
        "weight": 2.5,
        "chromadb_similarity": 0.87,
        "elasticsearch_match": true,
        "combined_score": 2.3,
        "passed": true,
        "evidence": "Birth certificate found with Thane district (valid area)",
        "supporting_documents": ["D-APP-2025-001-birth"]
      }
    ],
    
    "document_priority_analysis": {
      "top_3_critical": {
        "present": 1,
        "missing": 2,
        "score_impact": "HIGH_NEGATIVE",
        "details": [
          {"doc": "parent_certificate", "status": "MISSING", "impact": -3.0},
          {"doc": "birth_certificate", "status": "VERIFIED", "impact": +2.3},
          {"doc": "school_records", "status": "MISSING", "impact": -2.0}
        ]
      },
      "bottom_3_supporting": {
        "present": 2,
        "missing": 1,
        "score_impact": "POSITIVE",
        "bonus_points": 1.3
      }
    },
    
    "legal_precedent_analysis": {
      "applicable_cases": ["Kumari Madhuri Patil vs Additional Commissioner"],
      "precedent_impact": "NEGATIVE", 
      "reason": "Family records may show 'Koli' without 'Mahadev' - requires verification",
      "score_penalty": -0.5
    },
    
    "recommendation": {
      "decision": "MANUAL_REVIEW",
      "confidence": "MEDIUM",
      "primary_reason": "Missing critical parental documentation",
      "action_required": "Request father's tribal certificate and verify school records",
      "estimated_approval_probability": 0.45
    }
  },
  
  "admin_decision_summary": "Application APP-2025-001 scores 63% for ST_KOLI_MAHADEV eligibility. Birth certificate verified for correct geographical area, but missing critical parental tribal certificate. School records also absent. Legal precedent requires careful verification due to Koli vs Mahadev Koli distinction. Recommend manual review with document collection before final decision."
}
```

### GET /subcast/rules/{subcast_id}
Returns complete rule configuration for specified subcast.

### POST /subcast/batch-evaluate
Process multiple applications simultaneously.

### GET /admin/dashboard/{application_id}
Formatted admin-friendly report for decision makers.

## 6. Hybrid search implementation

### ChromaDB Integration
```python
# ChromaDB service setup
def setup_chromadb_collection():
    client = chromadb.PersistentClient(path="./chromadb_data")
    openai_ef = embedding_functions.OpenAIEmbeddingFunction(
        api_key=os.getenv("OPENAI_API_KEY"),
        model_name="text-embedding-ada-002"
    )
    
    collection = client.create_collection(
        name="subcast_rules",
        embedding_function=openai_ef,
        metadata={"description": "Subcast eligibility rules with legal precedents"}
    )
    return collection

def semantic_search(applicant_description, subcast_id):
    results = collection.query(
        query_texts=[applicant_description],
        where={"subcast_id": subcast_id},
        n_results=10,
        include=['documents', 'metadatas', 'distances']
    )
    
    # Convert distances to similarity scores
    similarities = [1 - dist for dist in results['distances'][0]]
    return similarities, results['metadatas'][0]
```

### Elasticsearch Integration  
```python
def structured_search(applicant_data, subcast_id):
    # Geographic matching
    geo_query = {
        "bool": {
            "must": [{"term": {"subcast_id": subcast_id}}],
            "should": [
                {"terms": {"geographical_areas": [applicant_data.birth_place]}},
                {"terms": {"traditional_occupations": [applicant_data.family_occupation]}}
            ]
        }
    }
    
    geo_results = es_client.search(index="subcast_rules", body={"query": geo_query})
    
    # Document type matching
    doc_types = [doc.doc_type for doc in applicant_data.documents]
    doc_query = {
        "terms": {"required_document_types": doc_types}
    }
    
    doc_results = es_client.search(index="subcast_rules", body={"query": doc_query})
    
    return combine_es_results(geo_results, doc_results)
```

### Hybrid Scoring Algorithm
```python
def calculate_hybrid_score(chromadb_results, elasticsearch_results, config):
    # Weighted combination
    similarity_score = sum(chromadb_results.similarities) * config.chromadb_weight
    exact_score = sum(elasticsearch_results.match_scores) * config.elasticsearch_weight
    
    # Document priority bonus/penalty
    priority_score = calculate_priority_score(document_analysis) * config.priority_weight
    
    # Legal precedent adjustments
    legal_penalty = apply_legal_precedent_rules(applicant_data)
    
    final_score = similarity_score + exact_score + priority_score + legal_penalty
    
    return {
        "raw_score": final_score,
        "percentage": (final_score / max_possible_score) * 100,
        "components": {
            "similarity": similarity_score,
            "exact_match": exact_score, 
            "document_priority": priority_score,
            "legal_adjustment": legal_penalty
        }
    }
```

## 7. CLI & Example usage

**CLI command**:
```bash
python -m subcast.cli evaluate \
  --applicant ./step1_build/APP-2025-001_complete.json \
  --validation ./step2_build/APP-2025-001_precheck_report.json \
  --subcast ST_KOLI_MAHADEV \
  --config ./config/subcast_rules.yaml
```

**API usage**:
```bash
curl -X POST "http://localhost:8002/subcast/evaluate" \
  -H "Content-Type: application/json" \
  -d '{
    "applicant_profile": {...},
    "validation_report": {...},
    "claimed_subcast": "ST_KOLI_MAHADEV"
  }'
```

## 8. Example run (using existing test data)

**Input**: APP-2025-001 from Step 2 + claimed subcast ST_KOLI_MAHADEV

**ChromaDB Analysis**:
- Applicant description embedding similarity: 0.73 (good tribal characteristics match)
- Birth location rule similarity: 0.87 (strong geographical alignment)
- Parent requirement similarity: 0.23 (weak - missing documentation)

**Elasticsearch Analysis**:
- Geographical match: TRUE (birth place in valid districts)
- Document type match: PARTIAL (birth cert present, parent cert missing)
- Traditional occupation: FALSE (not specified)

**Combined Result**:
```json
{
  "final_score": 6.3,
  "percentage": 63.0,
  "recommendation": "MANUAL_REVIEW",
  "key_findings": {
    "strengths": ["Valid birth location", "Birth certificate verified"],
    "weaknesses": ["Missing parent certificate", "No school records"],
    "critical_gaps": ["Parent tribal certificate (weight 3.0)"]
  },
  "admin_action": "Request additional documentation before final decision"
}
```

## 9. Error handling & return codes

- **400 Bad Request** — Invalid JSON structure or missing required fields
- **404 Not Found** — Subcast ID not found in configuration
- **422 Unprocessable Entity** — ChromaDB or Elasticsearch unavailable
- **500 Internal Server Error** — Scoring algorithm failure or database errors

**Graceful Degradation**:
- If ChromaDB unavailable: Fall back to Elasticsearch-only scoring with adjusted weights
- If Elasticsearch unavailable: Use ChromaDB similarity-only scoring
- If both unavailable: Return error with fallback to Step 2 validation results

## 10. Tests & quality checks

### Unit Tests
- **Individual rule evaluation**: Test each rule type with crafted applicant data
- **Scoring algorithm**: Verify weighted combinations produce expected results
- **Legal precedent logic**: Test exclusion criteria and penalty calculations
- **Document priority**: Verify "top 3" vs "bottom 3" weight differences

### Integration Tests  
- **End-to-end workflow**: Step 1 → Step 2 → Step 3 with real data
- **Database integration**: ChromaDB + Elasticsearch query accuracy
- **Multiple subcasts**: Test different rule sets (ST_KOLI_MAHADEV, ST_BHIL, etc.)
- **Edge cases**: Missing data, all documents present, all documents missing

### Performance Tests
- **Response time**: < 2 seconds for single evaluation
- **Batch processing**: Handle 100 applications within 5 minutes
- **Database load**: Concurrent queries to ChromaDB and Elasticsearch

## 11. Deployment & config

### Docker Compose Setup
```yaml
version: '3.8'
services:
  chromadb:
    image: chromadb/chroma:latest
    ports: ["8000:8000"]
    volumes: ["chromadb_data:/chroma/chroma"]
    
  elasticsearch:
    image: docker.elastic.co/elasticsearch/elasticsearch:8.8.0
    environment:
      - discovery.type=single-node
      - xpack.security.enabled=false
    ports: ["9200:9200"]
    volumes: ["es_data:/usr/share/elasticsearch/data"]
    
  step3_api:
    build: .
    ports: ["8002:8002"]
    depends_on: [chromadb, elasticsearch]
    environment:
      - OPENAI_API_KEY=${OPENAI_API_KEY}
      - CHROMADB_URL=http://chromadb:8000
      - ELASTICSEARCH_URL=http://elasticsearch:9200
      - SUBCAST_CONFIG_PATH=/app/config/subcast_rules.yaml
```

### Environment Variables
```bash
OPENAI_API_KEY=sk-your-openai-key
CHROMADB_HOST=localhost
CHROMADB_PORT=8000
ELASTICSEARCH_URL=http://localhost:9200
SUBCAST_CONFIG_PATH=./config/subcast_rules.yaml
ENABLE_LLM_SUMMARIES=true
LEGAL_PRECEDENT_DB_PATH=./data/legal_precedents.json
LOG_LEVEL=INFO
```

## 12. Security & privacy

**PII Handling**:
- Encrypt Aadhaar numbers before storing in ChromaDB embeddings
- Redact sensitive information from search logs
- Hash document content for ChromaDB while preserving semantic meaning

**Access Control**:
- API key authentication for /subcast/evaluate endpoint
- Rate limiting: 100 requests per hour per API key
- Audit logging for all evaluation requests

**Data Encryption**:
- TLS 1.3 for all API communications
- ChromaDB data encrypted at rest
- Elasticsearch cluster security enabled

## 13. Next steps / enhancements

### Phase 2 Improvements
- **Advanced ML Models**: Train custom document classifiers for better type detection
- **Legal Database Integration**: Real-time updates from court judgment databases
- **Multi-language Support**: OCR and evaluation for regional languages
- **Automated Appeals**: Handle disputed decisions with additional evidence

### Production Features
- **Admin Dashboard**: Web UI for case management and decision tracking
- **Batch Processing**: Handle thousands of applications efficiently  
- **Performance Monitoring**: Real-time scoring accuracy and system health
- **Compliance Reporting**: Generate audit reports for government oversight

### Advanced Analytics
- **Decision Patterns**: ML analysis of approval/rejection trends
- **Document Quality**: Feedback loop to improve Step 1 OCR accuracy
- **Legal Precedent Mining**: Automatic extraction of rules from new court cases

## 14. Quick-start (one-line setup for devs)

1. **Start databases**: `docker-compose up chromadb elasticsearch -d`
2. **Load sample data**: `python data/setup_databases.py --load-sample-rules`  
3. **Start API**: `uvicorn app.main:app --reload --port 8002`
4. **Test evaluation**: `curl -X POST localhost:8002/subcast/evaluate -d @sample_request.json`

**Verification**: Should return 200 OK with complete evaluation report including ChromaDB similarities, Elasticsearch matches, and final percentage score.