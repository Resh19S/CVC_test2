#!/usr/bin/env python3
"""
Setup script to populate ChromaDB with subcast rules
"""
import os
import sys
import logging
from pathlib import Path

# Add parent directory to path to import app modules
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.services.chromadb_service import ChromaDBService

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def main():
    """Main setup function"""
    try:
        # Initialize ChromaDB service
        chromadb_service = ChromaDBService(
            host=os.getenv("CHROMADB_HOST", "localhost"),
            port=int(os.getenv("CHROMADB_PORT", "8000"))
        )
        
        logger.info("Connecting to ChromaDB...")
        chromadb_service.connect()
        
        # Load subcast rules
        config_path = os.getenv("SUBCAST_CONFIG_PATH", "./config/subcast_rules.yaml")
        if not os.path.exists(config_path):
            logger.error(f"Configuration file not found: {config_path}")
            sys.exit(1)
        
        logger.info(f"Loading subcast rules from {config_path}...")
        chromadb_service.load_subcast_rules(config_path)
        
        # Verify setup
        stats = chromadb_service.get_collection_stats()
        logger.info(f"Setup completed successfully!")
        logger.info(f"ChromaDB collection stats: {stats}")
        
        # Test search functionality
        logger.info("Testing search functionality...")
        test_description = "Applicant born in Maharashtra with Koli Mahadev family background"
        test_results = chromadb_service.semantic_search(test_description, "ST_KOLI_MAHADEV", n_results=3)
        
        logger.info(f"Test search returned {len(test_results.get('similarities', []))} results")
        if test_results.get('similarities'):
            logger.info(f"Top similarity score: {max(test_results['similarities']):.3f}")
        
        logger.info("ChromaDB setup completed successfully!")
        
    except Exception as e:
        logger.error(f"Setup failed: {str(e)}")
        sys.exit(1)

if __name__ == "__main__":
    main()