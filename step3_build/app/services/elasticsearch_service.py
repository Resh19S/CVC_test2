# from elasticsearch import Elasticsearch
# import os
# import logging
# from typing import List, Dict, Any, Optional
# import yaml

# logger = logging.getLogger(__name__)

# class ElasticsearchService:
#     def __init__(self, url: str = "http://localhost:9200"):
#         self.url = url
#         self.client = None
#         self.is_connected = False
        
#     def connect(self):
#         """Initialize Elasticsearch client"""
#         try:
#             self.client = Elasticsearch([self.url])
            
#             # Test connection
#             if not self.client.ping():
#                 raise Exception("Cannot connect to Elasticsearch")
                
#             # Create index if it doesn't exist
#             if not self.client.indices.exists(index="subcast_rules"):
#                 self.create_index()
                
#             self.is_connected = True
#             logger.info("Elasticsearch service connected successfully")
            
#         except Exception as e:
#             logger.error(f"Failed to connect to Elasticsearch: {str(e)}")
#             self.is_connected = False
#             raise
    
#     def create_index(self):
#         """Create Elasticsearch index with mapping"""
#         mapping = {
#             "mappings": {
#                 "properties": {
#                     "subcast_id": {"type": "keyword"},
#                     "rule_id": {"type": "keyword"},
#                     "rule_type": {"type": "keyword"},
#                     "description": {"type": "text"},
#                     "weight": {"type": "float"},
#                     "priority": {"type": "keyword"},
#                     "required": {"type": "boolean"},
#                     "geographical_areas": {"type": "keyword"},
#                     "traditional_occupations": {"type": "keyword"},
#                     "tribal_languages": {"type": "keyword"},
#                     "exclusion_criteria": {"type": "text"},
#                     "legal_precedents": {"type": "text"}
#                 }
#             }
#         }
        
#         self.client.indices.create(index="subcast_rules", mappings=mapping["mappings"])
#         logger.info("Created Elasticsearch index: subcast_rules")
    
#     def load_subcast_rules(self, config_path: str):
#         """Load subcast rules from YAML config into Elasticsearch"""
#         if not self.is_connected:
#             self.connect()
            
#         try:
#             with open(config_path, 'r') as f:
#                 config = yaml.safe_load(f)
            
#             documents_indexed = 0
            
#             for subcast_id, subcast_info in config['subcasts'].items():
#                 # Process critical documents (TOP 3)
#                 for rule_id, rule_data in subcast_info.get('critical_documents', {}).items():
#                     doc = {
#                         "subcast_id": subcast_id,
#                         "rule_id": f"{subcast_id}_{rule_id}",
#                         "rule_type": rule_id,
#                         "description": rule_data['description'],
#                         "weight": rule_data['weight'],
#                         "priority": rule_data['priority'],
#                         "required": rule_data['required'],
#                         "geographical_areas": subcast_info.get('geographical_areas', []),
#                         "traditional_occupations": rule_data.get('traditional_occupations', []),
#                         "tribal_languages": rule_data.get('tribal_languages', [])
#                     }
                    
#                     self.client.index(
#                         index="subcast_rules",
#                         id=f"{subcast_id}_{rule_id}",
#                         document=doc
#                     )
#                     documents_indexed += 1
                
#                 # Process supporting documents (BOTTOM 3)
#                 for rule_id, rule_data in subcast_info.get('supporting_documents', {}).items():
#                     doc = {
#                         "subcast_id": subcast_id,
#                         "rule_id": f"{subcast_id}_{rule_id}",
#                         "rule_type": rule_id,
#                         "description": rule_data['description'],
#                         "weight": rule_data['weight'],
#                         "priority": rule_data['priority'],
#                         "required": rule_data['required'],
#                         "geographical_areas": subcast_info.get('geographical_areas', []),
#                         "traditional_occupations": rule_data.get('traditional_occupations', []),
#                         "tribal_languages": rule_data.get('tribal_languages', [])
#                     }
                    
#                     self.client.index(
#                         index="subcast_rules",
#                         id=f"{subcast_id}_{rule_id}",
#                         body=doc
#                     )
#                     documents_indexed += 1
            
#             # Refresh index to make documents searchable
#             self.client.indices.refresh(index="subcast_rules")
#             logger.info(f"Loaded {documents_indexed} subcast rules into Elasticsearch")
            
#         except Exception as e:
#             logger.error(f"Failed to load subcast rules: {str(e)}")
#             raise
    
#     def structured_search(self, applicant_data: Dict[str, Any], subcast_id: str) -> Dict[str, Any]:
#         """Perform structured search for exact matches"""
#         if not self.is_connected:
#             raise Exception("Elasticsearch not connected")
            
#         try:
#             applicant = applicant_data.get('applicant', {})
#             documents = applicant_data.get('documents', [])
            
#             # Build search query
#             must_clauses = [{"term": {"subcast_id": subcast_id}}]
#             should_clauses = []
            
#             # Geographic matching
#             if applicant.get('birth_place'):
#                 should_clauses.append({
#                     "terms": {"geographical_areas": [applicant['birth_place']]}
#                 })
            
#             # Occupation matching
#             if applicant.get('family_occupation'):
#                 should_clauses.append({
#                     "terms": {"traditional_occupations": [applicant['family_occupation']]}
#                 })
            
#             # Language matching
#             if applicant.get('mother_tongue'):
#                 should_clauses.append({
#                     "terms": {"tribal_languages": [applicant['mother_tongue']]}
#                 })
            
#             # Document type matching
#             doc_types = []
#             for doc in documents:
#                 if doc.get('extracted_data', {}).get('document_type'):
#                     doc_types.append(doc['extracted_data']['document_type'])
            
#             if doc_types:
#                 should_clauses.append({
#                     "terms": {"description": doc_types}
#                 })
            
#             query = {
#                 "query": {
#                     "bool": {
#                         "must": must_clauses,
#                         "should": should_clauses,
#                         "minimum_should_match": 0 if not should_clauses else 1
#                     }
#                 },
#                 "size": 20
#             }
            
#             response = self.client.search(index="subcast_rules", **query)
            
#             matches = []
#             for hit in response['hits']['hits']:
#                 matches.append({
#                     'rule_id': hit['_source']['rule_type'],
#                     'exact_match_score': hit['_score'],
#                     'weight': hit['_source']['weight'],
#                     'priority': hit['_source']['priority'],
#                     'required': hit['_source']['required'],
#                     'matched_criteria': hit['_source'],
#                     'document': hit['_source']
#                 })
            
#             return {
#                 'matches': matches,
#                 'total_matches': len(matches),
#                 'max_score': response['hits']['max_score'] if matches else 0
#             }
            
#         except Exception as e:
#             logger.error(f"Structured search failed: {str(e)}")
#             raise
    
#     def check_exclusion_criteria(self, applicant_data: Dict[str, Any], subcast_id: str) -> List[Dict[str, Any]]:
#         """Check if applicant meets any exclusion criteria"""
#         violations = []
        
#         try:
#             # Load config to check exclusion criteria
#             config_path = os.getenv("SUBCAST_CONFIG_PATH", "./config/subcast_rules.yaml")
#             with open(config_path, 'r') as f:
#                 config = yaml.safe_load(f)
            
#             subcast_config = config['subcasts'].get(subcast_id, {})
#             exclusion_criteria = subcast_config.get('exclusion_criteria', [])
            
#             applicant = applicant_data.get('applicant', {})
#             documents = applicant_data.get('documents', [])
            
#             for criterion in exclusion_criteria:
#                 rule = criterion['rule']
                
#                 if rule == "koli_without_mahadev":
#                     # Check if any document mentions "Koli" without "Mahadev"
#                     for doc in documents:
#                         ocr_text = doc.get('ocr_text', '').lower()
#                         summary = doc.get('summary', '').lower()
                        
#                         if ('koli' in ocr_text or 'koli' in summary) and \
#                            ('mahadev' not in ocr_text and 'mahadev' not in summary):
#                             violations.append({
#                                 'rule': rule,
#                                 'description': criterion['description'],
#                                 'penalty': criterion['weight_penalty'],
#                                 'evidence': f"Document {doc.get('doc_id')} contains 'Koli' without 'Mahadev'"
#                             })
                
#                 elif rule == "sibling_certificate_invalidated":
#                     # This would require external data about family members
#                     # For now, we'll skip this check
#                     pass
            
#             return violations
            
#         except Exception as e:
#             logger.error(f"Failed to check exclusion criteria: {str(e)}")
#             return []
    
#     def get_index_stats(self) -> Dict[str, Any]:
#         """Get statistics about the Elasticsearch index"""
#         if not self.is_connected:
#             return {"connected": False}
            
#         try:
#             stats = self.client.indices.stats(index="subcast_rules")
#             count = stats['indices']['subcast_rules']['total']['docs']['count']
            
#             return {
#                 "connected": True,
#                 "total_documents": count,
#                 "index_name": "subcast_rules"
#             }
#         except Exception as e:
#             logger.error(f"Failed to get index stats: {str(e)}")
#             return {"connected": False, "error": str(e)}
    
#     def health_check(self) -> bool:
#         """Check if Elasticsearch service is healthy"""
#         try:
#             if not self.is_connected:
#                 self.connect()
            
#             return self.client.ping()
#         except:
#             return False