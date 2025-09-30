# eTribe Validity – Step 3 MVP Plan
## Subcast Rule Matching with ChromaDB + Elasticsearch

### MVP Objective
Build a hybrid search system that evaluates applicant eligibility against specific subcast rules using ChromaDB for semantic similarity matching and Elasticsearch for structured rule queries, providing weighted scoring and admin decision support.

### Core MVP Features (Must Have)
1. **ChromaDB Vector Search**: Semantic matching of applicant profiles against subcast characteristics
2. **Elasticsearch Rule Engine**: Structured queries for exact document and criteria matching  
3. **Hybrid Scoring System**: Combines vector similarity + exact matches into weighted scores
4. **Document Prioritization**: "Top 3" critical vs "Bottom 3" optional document ranking
5. **Admin Decision Reports**: Clear percentage scores with recommendations
6. **Integration Pipeline**: Seamless processing of Step 1 + Step 2 outputs

### Tech Stack (MVP)
- **Language**: Python 3.10+
- **Web Framework**: FastAPI (consistent with Steps 1 & 2)
- **Vector Database**: ChromaDB for semantic search
- **Search Engine**: Elasticsearch for structured queries
- **LLM**: OpenAI API for embeddings and summaries
- **Containerization**: Docker Compose for database setup
- **Dependencies**: chromadb, elasticsearch-py, openai, fastapi

### MVP Architecture
```
Step 2 Validation Report → Step 3 API → Hybrid Processing:
  1. Load Applicant + Validation Data
  2. ChromaDB Semantic Search (similarity matching)
  3. Elasticsearch Structured Search (exact rule matching)
  4. Document Priority Analysis (top 3 vs bottom 3)
  5. Weighted Score Calculation
  6. Admin Decision Report Generation
```

### Input/Output Flow
```
Input: Step 2 Validation Report JSON + Claimed Subcast ID
  ↓
ChromaDB: "How similar is this applicant to typical ST_KOLI_MAHADEV patterns?"
Elasticsearch: "Does applicant have required birth location + parent certificate?"
  ↓
Combined Score: Semantic(40%) + Structured(40%) + Document Priority(20%)
  ↓
Output: "Meets 6.5/10 rules (65%) - MANUAL REVIEW REQUIRED"
```

### Data Models

#### Input from Step 2
```json
{
  "applicant_profile": { /* ApplicantProfile from Step 1 */ },
  "validation_report": { /* PrecheckReport from Step 2 */ },
  "claimed_subcast": "ST_KOLI_MAHADEV"
}
```

#### Subcast Rule Configuration
```yaml
ST_KOLI_MAHADEV:
  name: "Koli Mahadev (Scheduled Tribe)"
  state: "Maharashtra" 
  category: "ST"
  approval_threshold: 70.0  # Minimum % for approval
  
  critical_documents:  # TOP 3 - High weight
    parent_tribal_certificate:
      weight: 3.0
      required: true
      description: "Parent's valid tribal certificate"
    birth_certificate: 
      weight: 2.5
      required: true
      description: "Birth certificate specifying Koli Mahadev"
    school_leaving_certificate:
      weight: 2.0
      required: true  
      description: "School records showing Mahadev Koli caste"
      
  supporting_documents:  # BOTTOM 3 - Lower weight
    community_acceptance:
      weight: 1.0
      required: false
      description: "Community elder recommendations"
    traditional_occupation:
      weight: 0.8
      required: false
      description: "Family traditional occupation proof"
    language_proficiency:
      weight: 0.5
      required: false
      description: "Tribal language proficiency"

  validation_rules:
    geographical_areas: ["Thane", "Raigad", "Mumbai Suburban"]
    exclusion_criteria: 
      - "If family records show 'Koli' without 'Mahadev' → automatic review"
      - "If sibling certificates invalidated → negative evidence"
    legal_precedents:
      - "Kumari Madhuri Patil case: Koli ≠ Mahadev Koli"
```

#### Step 3 Output Format
```json 
{
  "subcast_legal_analysis": {
    "applicant_id": "APP-2025-001",
    "claimed_subcast": "ST_KOLI_MAHADEV",
    
    "supporting_precedents": [
      {
        "case_title": "Shivaji Patil vs State of Maharashtra",
        "court": "Bombay High Court",
        "date": "2018-03-15",
        "document_url": "https://your-drive-link/case1.pdf",
        "relevance_score": 0.87,
        "key_similarities": [
          "Born in Thane district (designated tribal area)",
          "Father's school records show Mahadev Koli",
          "Traditional fishing occupation"
        ],
        "outcome": "GRANTED - ST certificate validated"
      }
    ],
    
    "contradicting_precedents": [
      {
        "case_title": "Ramesh Koli vs Scrutiny Committee", 
        "court": "Bombay High Court",
        "date": "2020-07-22",
        "document_url": "https://your-drive-link/case2.pdf",
        "relevance_score": 0.72,
        "key_differences": [
          "School records showed only 'Koli' without 'Mahadev'",
          "No parental tribal certificate",
          "Birth outside designated areas"
        ],
        "outcome": "REJECTED - Certificate invalidated"
      }
    ],
    
    "legal_analysis": {
      "current_applicant_strengths": [
        "Birth location matches successful cases",
        "Similar geographical background to granted cases"
      ],
      "current_applicant_weaknesses": [
        "Missing parental certificate (common rejection reason)",
        "School records not verified (critical requirement)"
      ],
      "probability_assessment": "Medium - mixed precedent alignment"
    },
    
    "draft_suggestions": [
      "Obtain father's original school leaving certificate showing 'Mahadev Koli'",
      "Collect community elder attestation (present in 80% of successful cases)",
      "Document traditional occupation evidence (fishing/agriculture)"
    ]
  }
}
```

### Implementation Steps

#### Phase 1: Infrastructure Setup (Day 1)
1. **Project Structure**
   ```
   step3_build/
   ├── app/
   │   ├── main.py              # FastAPI application
   │   ├── models.py            # Pydantic models for input/output
   │   └── services/
   │       ├── chromadb_service.py    # Vector search logic
   │       ├── elasticsearch_service.py  # Structured search logic
   │       ├── hybrid_matcher.py      # Combines both search results
   │       └── llm_service.py         # Summary generation
   ├── config/
   │   └── subcast_rules.yaml     # Subcast definitions and rules
   ├── data/
   │   ├── setup_chromadb.py     # Populate vector database
   │   └── setup_elasticsearch.py  # Populate search index
   ├── docker-compose.yml        # ChromaDB + Elasticsearch containers
   ├── requirements.txt
   └── README.md
   ```

2. **Docker Setup**
   ```yaml
   version: '3.8'
   services:
     chromadb:
       image: chromadb/chroma:latest
       ports:
         - "8000:8000"
       volumes:
         - chromadb_data:/chroma/chroma
         
     elasticsearch:
       image: docker.elastic.co/elasticsearch/elasticsearch:8.8.0
       environment:
         - discovery.type=single-node
         - xpack.security.enabled=false
       ports:
         - "9200:9200"
       volumes:
         - es_data:/usr/share/elasticsearch/data
   ```

#### Phase 2: Database Population (Day 2)
1. **ChromaDB Collection Setup**
   - Create collections for subcast rule embeddings
   - Generate embeddings for rule descriptions using OpenAI
   - Store metadata for weights, requirements, and categories

2. **Elasticsearch Index Creation**
   - Define mapping for structured subcast rule data
   - Index geographical areas, document requirements, exclusion criteria
   - Create aggregation queries for rule matching

3. **Sample Data Loading**
   - Load 3 test subcasts: ST_KOLI_MAHADEV, ST_BHIL_GUJARATI, SC_MAHAR
   - Based on real legal precedents from your documents
   - Include document priority rankings (top 3 vs bottom 3)

#### Phase 3: Hybrid Search Engine (Day 3-4)
1. **ChromaDB Service**
   ```python
   class ChromaDBService:
       def semantic_search(self, applicant_description, subcast_id):
           # Generate embedding for applicant profile
           # Search for similar subcast characteristics
           # Return similarity scores with rule metadata
   ```

2. **Elasticsearch Service**
   ```python
   class ElasticsearchService:
       def structured_search(self, applicant_data, subcast_id):
           # Query geographical requirements
           # Check document presence against requirements
           # Evaluate exclusion criteria
   ```

3. **Hybrid Matcher**
   ```python
   class HybridSubcastMatcher:
       def evaluate_applicant(self, step2_data, claimed_subcast):
           # Combine ChromaDB + Elasticsearch results
           # Apply document priority weights
           # Calculate final score and recommendation
   ```

#### Phase 4: API Development (Day 5)
1. **REST Endpoints**
   - `POST /subcast/evaluate` - Main evaluation endpoint
   - `GET /subcast/rules/{subcast_id}` - Get rules for specific subcast
   - `GET /admin/report/{application_id}` - Formatted admin report
   - `GET /health` - Service health check

2. **Integration with Steps 1 & 2**
   - Accept Step 2 validation report as input
   - Extract applicant profile data for analysis
   - Maintain data consistency across pipeline

#### Phase 5: Testing & Validation (Day 6)
1. **Test with Existing Data**
   - Process APP-2025-001, APP-2025-002, APP-2025-003
   - Assign different subcasts to each for variety
   - Generate admin reports for each case

2. **Document Priority Testing**
   - Verify "top 3" vs "bottom 3" weight differences
   - Test edge cases (all critical docs missing)
   - Validate scoring algorithm accuracy

### Test Scenarios

#### Test Case 1: APP-2025-001 → ST_KOLI_MAHADEV
- **Expected**: High birth certificate match, missing parent cert
- **Scenario**: 62% score - MANUAL_REVIEW
- **Document Analysis**: 1/3 critical docs present

#### Test Case 2: APP-2025-002 → ST_BHIL_GUJARATI  
- **Expected**: Good geographical match, education alignment
- **Scenario**: 78% score - APPROVE
- **Document Analysis**: 3/3 critical docs present

#### Test Case 3: APP-2025-003 → SC_MAHAR
- **Expected**: Missing multiple critical documents
- **Scenario**: 35% score - REJECT
- **Document Analysis**: 0/3 critical docs present

### Environment Variables (.env)
```bash
OPENAI_API_KEY=your_openai_key_here
CHROMADB_HOST=localhost
CHROMADB_PORT=8000
ELASTICSEARCH_URL=http://localhost:9200
SUBCAST_CONFIG_PATH=./config/subcast_rules.yaml
ENABLE_LLM_SUMMARIES=true
```

### Success Criteria
1. ✅ Process Step 2 validation reports successfully
2. ✅ ChromaDB semantic search returns relevant similarity scores
3. ✅ Elasticsearch structured queries match exact requirements
4. ✅ Document priority system correctly weights top 3 vs bottom 3
5. ✅ Combined scoring produces meaningful percentages (30-90% range)
6. ✅ Admin reports provide clear approval/rejection recommendations
7. ✅ Integration with existing Step 1/2 data works seamlessly

### Integration Pipeline
```bash
# Complete workflow
Step 1: CSV → Document Processing → ApplicantProfile JSON
Step 2: ApplicantProfile → Validation → PrecheckReport JSON  
Step 3: PrecheckReport → Subcast Matching → EligibilityScore JSON

# API calls
curl -X POST "localhost:5000/process-csv" -F "file=@data.csv"
curl -X POST "localhost:8001/precheck/evaluate" -d @applicant.json  
curl -X POST "localhost:8002/subcast/evaluate" -d @validation_report.json
```

### Next Steps After MVP
1. **Advanced ML Models**: Train custom document classifiers
2. **Legal Precedent Database**: Expand court case knowledge base  
3. **Multi-state Support**: Add more regional subcast rules
4. **Appeal Process**: Handle validation disputes and reviews
5. **Audit Trail**: Complete decision history and compliance logging
6. **Performance Optimization**: Caching and batch processing
7. **Admin Dashboard**: Web UI for case management and reporting

### Risk Mitigation
1. **Database Failures**: Graceful degradation when ChromaDB/Elasticsearch unavailable
2. **Scoring Edge Cases**: Handle scenarios with missing data gracefully
3. **Legal Compliance**: Ensure decisions align with court precedents
4. **Performance**: Optimize for sub-second response times
5. **Data Quality**: Validate subcast rule data integrity on startup

This MVP establishes the foundation for intelligent subcast eligibility determination using state-of-the-art hybrid search technology while maintaining compatibility with the existing eTribe validation pipeline.