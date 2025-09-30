import re
from typing import Dict, List, Optional

class CasteDetectionService:
    def __init__(self):
        self.caste_patterns = {
            "ST_KOLI_MAHADEV": [
                r"koli\s+mahadev",
                r"mahadev\s+koli", 
                r"scheduled\s+tribe.*koli",
                r"st.*koli.*mahadev"
            ],
            "OBC_THAKUR_RAJASTHAN": [
                r"thakur",
                r"other\s+backward.*thakur",
                r"obc.*thakur",
                r"rajasthan.*thakur"
            ]
        }
    
    def detect_caste_from_text(self, text: str) -> Optional[str]:
        """Detect caste from uploaded draft text"""
        text_lower = text.lower()
        
        for caste, patterns in self.caste_patterns.items():
            for pattern in patterns:
                if re.search(pattern, text_lower):
                    return caste
        return None
    
    def extract_gaps_from_text(self, text: str) -> Dict[str, List[str]]:
        """Extract mentioned strengths/weaknesses from draft"""
        strengths = []
        weaknesses = []
        
        # Look for common gap indicators
        if re.search(r"birth.*certificate.*verified|valid.*birth", text.lower()):
            strengths.append("Birth certificate verified")
        if re.search(r"missing.*parent|no.*parent.*certificate", text.lower()):
            weaknesses.append("Missing parental certificate")
        if re.search(r"school.*record.*consistent", text.lower()):
            strengths.append("School records consistent")
        if re.search(r"insufficient.*evidence|lacking.*documentation", text.lower()):
            weaknesses.append("Insufficient supporting evidence")
            
        return {"strengths": strengths, "weaknesses": weaknesses}