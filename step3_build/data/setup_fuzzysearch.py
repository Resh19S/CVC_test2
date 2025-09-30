#!/usr/bin/env python3
"""
Setup script to initialize FuzzySearch service with subcast rules
"""
import os
import sys
import logging
from pathlib import Path

# Add parent directory to path to import app modules
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.services.fuzzysearch_service import FuzzySearchService

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def main():
    """Main setup function"""
    try:
        # Initialize FuzzySearch service
        fuzzysearch_service = FuzzySearchService()
        
        # Load subcast rules
        config_path = os.getenv("SUBCAST_CONFIG_PATH", "./config/subcast_rules.yaml")
        if not os.path.exists(config_path):
            logger.error(f"Configuration file not found: {config_path}")
            sys.exit(1)
        
        logger.info(f"Loading subcast rules from {config_path}...")
        fuzzysearch_service.load_subcast_rules(config_path)
        
        # Verify setup
        stats = fuzzysearch_service.get_service_stats()
        logger.info(f"Setup completed successfully!")
        logger.info(f"FuzzySearch service stats: {stats}")
        
        # Test search functionality
        logger.info("Testing fuzzy search functionality...")
        test_location = fuzzysearch_service.fuzzy_match_location("Thane", "ST_KOLI_MAHADEV")
        logger.info(f"Location test (Thane): {test_location}")
        
        test_occupation = fuzzysearch_service.fuzzy_match_occupation("Fishing", "ST_KOLI_MAHADEV")
        logger.info(f"Occupation test (Fishing): {test_occupation}")
        
        logger.info("FuzzySearch setup completed successfully!")
        
    except Exception as e:
        logger.error(f"Setup failed: {str(e)}")
        sys.exit(1)

if __name__ == "__main__":
    main()