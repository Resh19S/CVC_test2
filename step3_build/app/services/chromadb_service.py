import chromadb
from chromadb.utils import embedding_functions
import os
import logging
from typing import List, Dict, Any, Optional
import yaml

logger = logging.getLogger(__name__)

class ChromaDBService:
    def __init__(self, host: str = "localhost", port: int = 8000):
        self.host = host
        self.port = port
        self.client = None
        self.collection = None
        self.openai_ef = None
        self.is_connected = False
        
    def connect(self):
        """Initialize ChromaDB client and collection"""
        try:
            if self.host == "localhost":
                # For local development
                self.client = chromadb.PersistentClient(
                    path=os.getenv("CHROMADB_PERSIST_DIRECTORY", "./chromadb_data")
                )
            else:
                # For Docker/production
                self.client = chromadb.HttpClient(host=self.host, port=self.port)
            
            # Initialize OpenAI embedding function
            openai_api_key = os.getenv("OPENAI_API_KEY")
            if not openai_api_key:
                logger.warning("OPENAI_API_KEY not found - using default embeddings")
                self.openai_ef = embedding_functions.DefaultEmbeddingFunction()
            else:
                self.openai_ef = embedding_functions.OpenAIEmbeddingFunction(
                    api_key=openai_api_key,
                    model_name="text-embedding-ada-002"
                )

            
            # Get or create collection
            try:
                self.collection = self.client.get_collection(
                    name="subcast_rules",
                    embedding_function=self.openai_ef
                )
                logger.info("Connected to existing ChromaDB collection")
            except:
                self.collection = self.client.create_collection(
                    name="subcast_rules",
                    embedding_function=self.openai_ef
                )
                logger.info("Created new ChromaDB collection")
                
            self.is_connected = True
            logger.info(f"ChromaDB service connected successfully")
            
        except Exception as e:
            logger.error(f"Failed to connect to ChromaDB: {str(e)}")
            self.is_connected = False
            raise
    
    def load_subcast_rules(self, config_path: str):
        """Load subcast rules from YAML config into ChromaDB"""
        if not self.is_connected:
            self.connect()
            
        try:
            with open(config_path, 'r') as f:
                config = yaml.safe_load(f)
            
            documents = []
            ids = []
            metadatas = []
            
            for subcast_id, subcast_info in config['subcasts'].items():
                # Process critical documents (TOP 3)
                for rule_id, rule_data in subcast_info.get('critical_documents', {}).items():
                    doc_text = rule_data['chromadb_text']
                    
                    documents.append(doc_text)
                    ids.append(f"{subcast_id}_{rule_id}")
                    metadatas.append({
                        "subcast_id": subcast_id,
                        "rule_type": rule_id,
                        "weight": rule_data['weight'],
                        "priority": rule_data['priority'],
                        "required": rule_data['required'],
                        "description": rule_data['description']
                    })
                
                # Process supporting documents (BOTTOM 3)
                for rule_id, rule_data in subcast_info.get('supporting_documents', {}).items():
                    doc_text = rule_data['chromadb_text']
                    
                    documents.append(doc_text)
                    ids.append(f"{subcast_id}_{rule_id}")
                    metadatas.append({
                        "subcast_id": subcast_id,
                        "rule_type": rule_id,
                        "weight": rule_data['weight'],
                        "priority": rule_data['priority'],
                        "required": rule_data['required'],
                        "description": rule_data['description']
                    })
            
            # Add documents to ChromaDB
            if documents:
                self.collection.add(
                    documents=documents,
                    ids=ids,
                    metadatas=metadatas
                )
                logger.info(f"Loaded {len(documents)} subcast rules into ChromaDB")
            else:
                logger.warning("No subcast rules found in config")
                
        except Exception as e:
            logger.error(f"Failed to load subcast rules: {str(e)}")
            raise
    
    def semantic_search(self, applicant_description: str, subcast_id: str, n_results: int = 10) -> Dict[str, Any]:
        """Perform semantic similarity search for applicant against subcast rules"""
        if not self.is_connected:
            raise Exception("ChromaDB not connected")
            
        try:
            results = self.collection.query(
                query_texts=[applicant_description],
                where={"subcast_id": subcast_id},
                n_results=n_results,
                include=['documents', 'metadatas', 'distances']
            )
            
            if not results['ids'][0]:
                logger.warning(f"No rules found for subcast: {subcast_id}")
                return {
                    'similarities': [],
                    'metadatas': [],
                    'documents': []
                }
            
            # Convert distances to similarities (1 - distance)
            similarities = [1 - dist for dist in results['distances'][0]]
            
            return {
                'similarities': similarities,
                'metadatas': results['metadatas'][0],
                'documents': results['documents'][0]
            }
            
        except Exception as e:
            logger.error(f"Semantic search failed: {str(e)}")
            raise
    
    def create_applicant_description(self, applicant_profile: Dict[str, Any]) -> str:
        """Create comprehensive text description for vector embedding"""
        applicant = applicant_profile.get('applicant', {})
        documents = applicant_profile.get('documents', [])
        
        # Build applicant description
        desc_parts = [
            f"Applicant Profile:",
            f"Name: {applicant.get('first_name', '')} {applicant.get('last_name', '')}",
            f"Birth Place: {applicant.get('birth_place', 'Not specified')}",
            f"Mother Tongue: {applicant.get('mother_tongue', 'Not specified')}",
            f"Family Occupation: {applicant.get('family_occupation', 'Not specified')}",
            f"Father's Name: {applicant.get('father_name', 'Not specified')}",
            f"Claimed Tribe: {applicant.get('claimed_tribe', 'Not specified')}",
            f"Certificate Number: {applicant.get('certificate_no', 'Not specified')}",
            f"",
            f"Documents Provided:"
        ]
        
        # Add document summaries
        for doc in documents:
            if doc.get('summary'):
                doc_type = doc.get('extracted_data', {}).get('document_type', 'Document')
                desc_parts.append(f"- {doc_type}: {doc['summary'][:200]}")
        
        # Add OCR text excerpts for key documents
        for doc in documents:
            if doc.get('ocr_text') and len(doc['ocr_text']) > 100:
                desc_parts.append(f"- OCR Content: {doc['ocr_text'][:300]}...")
        
        return "\n".join(desc_parts)
    
    def get_collection_stats(self) -> Dict[str, Any]:
        """Get statistics about the ChromaDB collection"""
        if not self.is_connected:
            return {"connected": False}
            
        try:
            count = self.collection.count()
            return {
                "connected": True,
                "total_documents": count,
                "collection_name": "subcast_rules"
            }
        except Exception as e:
            logger.error(f"Failed to get collection stats: {str(e)}")
            return {"connected": False, "error": str(e)}
    
    def health_check(self) -> bool:
        """Check if ChromaDB service is healthy"""
        try:
            if not self.is_connected:
                self.connect()
            
            # Simple test query
            self.collection.query(
                query_texts=["test"],
                n_results=1
            )
            return True
        except:
            return False