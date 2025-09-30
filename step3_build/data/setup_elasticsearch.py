# #!/usr/bin/env python3
# """
# Setup script to populate Elasticsearch with subcast rules
# """
# import os
# import sys
# import logging
# from pathlib import Path

# # Add parent directory to path to import app modules
# sys.path.insert(0, str(Path(__file__).parent.parent))

# from app.services.elasticsearch_service import ElasticsearchService

# logging.basicConfig(level=logging.INFO)
# logger = logging.getLogger(__name__)

# def main():
#     """Main setup function"""
#     try:
#         # Initialize Elasticsearch service
#         elasticsearch_service = ElasticsearchService(
#             url=os.getenv("ELASTICSEARCH_URL", "http://localhost:9200")
#         )
        
#         logger.info("Connecting to Elasticsearch...")
#         elasticsearch_service.connect()
        
#         # Load subcast rules
#         config_path = os.getenv("SUBCAST_CONFIG_PATH", "./config/subcast_rules.yaml")
#         if not os.path.exists(config_path):
#             logger.error(f"Configuration file not found: {config_path}")
#             sys.exit(1)
        
#         logger.info(f"Loading subcast rules from {config_path}...")
#         elasticsearch_service.load_subcast_rules(config_path)
        
#         # Verify setup
#         stats = elasticsearch_service.get_index_stats()
#         logger.info(f"Setup completed successfully!")
#         logger.info(f"Elasticsearch index stats: {stats}")
        
#         # Test search functionality
#         logger.info("Testing search functionality...")
#         test_applicant = {
#             "applicant": {
#                 "birth_place": "Thane",
#                 "family_occupation": "Fishing",
#                 "mother_tongue": "Marathi"
#             },
#             "documents": [
#                 {
#                     "extracted_data": {"document_type": "Birth Certificate"}
#                 }
#             ]
#         }
        
#         test_results = elasticsearch_service.structured_search(test_applicant, "ST_KOLI_MAHADEV")
#         logger.info(f"Test search returned {test_results.get('total_matches', 0)} matches")
        
#         logger.info("Elasticsearch setup completed successfully!")
        
#     except Exception as e:
#         logger.error(f"Setup failed: {str(e)}")
#         sys.exit(1)

# if __name__ == "__main__":
#     main()