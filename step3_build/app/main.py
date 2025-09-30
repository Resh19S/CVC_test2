from fastapi import FastAPI, HTTPException, BackgroundTasks, Form, File, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import logging
import os
import docx
import tempfile
from datetime import datetime
from typing import Dict, Any, List

from .models import SubcastEvaluationRequest, SubcastEvaluationResponse, SubcastLegalResponse
from .services.hybrid_matcher import HybridSubcastMatcher
from .services.chromadb_service import ChromaDBService

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="eTribe Step 3: Subcast Rule Matching API",
    description="Hybrid ChromaDB + FuzzySearch subcast eligibility evaluation system with legal precedent analysis",
    version="2.0.0"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global service instances
hybrid_matcher = None

@app.on_event("startup")
async def startup_event():
    """Initialize services on startup"""
    global hybrid_matcher
    try:
        logger.info("Initializing Step 3 services...")
        hybrid_matcher = HybridSubcastMatcher()
        hybrid_matcher.initialize()
        logger.info("Step 3 services initialized successfully")
    except Exception as e:
        logger.error(f"FATAL: Failed to initialize services: {str(e)}")
        # Allow app to start even if services fail, so health checks can still report
        # raise # Removed raise to allow graceful failure reporting

def extract_text_from_docx(file_path: str) -> str:
    """Extract text from Word document with better error handling"""
    try:
        import docx
        doc = docx.Document(file_path)
        full_text = []
        for paragraph in doc.paragraphs:
            if paragraph.text.strip():  # Only add non-empty paragraphs
                full_text.append(paragraph.text)
        
        extracted = '\n'.join(full_text)
        if not extracted.strip():
            raise ValueError("No text content found in the document")
        
        return extracted
        
    except Exception as e:
        # If python-docx fails, provide more detailed error info
        raise HTTPException(
            status_code=400, 
            detail=f"Failed to read Word document. Error: {str(e)}. Please ensure the file is a valid .docx format (not .doc or corrupted file)"
        )

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    try:
        if not hybrid_matcher:
            return JSONResponse(
                status_code=503,
                content={
                    "status": "unhealthy",
                    "error": "Services not initialized",
                    "timestamp": datetime.utcnow().isoformat()
                }
            )
        
        health_status = hybrid_matcher.health_check()
        
        all_healthy = health_status.get("chromadb", False) and health_status.get("fuzzysearch", False) and health_status.get("legal_precedent_service", False)
        
        return JSONResponse(
            status_code=200 if all_healthy else 503,
            content={
                "status": "healthy" if all_healthy else "degraded",
                "services": health_status,
                "timestamp": datetime.utcnow().isoformat()
            }
        )
    except Exception as e:
        logger.error(f"Health check failed: {str(e)}")
        return JSONResponse(
            status_code=500,
            content={
                "status": "unhealthy",
                "error": str(e),
                "timestamp": datetime.utcnow().isoformat()
            }
        )

@app.post("/subcast/evaluate")
async def evaluate_subcast_eligibility(request: SubcastEvaluationRequest):
    """NEW: Main endpoint to evaluate applicant with legal precedent analysis (Corresponds to /legal/analysis in my previous version)"""
    try:
        if not hybrid_matcher:
            raise HTTPException(status_code=503, detail="Services not initialized")
        
        logger.info(f"Evaluating {request.applicant_profile.get('application_id')} for {request.claimed_subcast} - LEGAL ANALYSIS")
        
        # Perform legal precedent analysis
        evaluation_result = hybrid_matcher.evaluate_applicant(
            applicant_profile=request.applicant_profile,
            validation_report=request.validation_report,
            claimed_subcast=request.claimed_subcast
        )
        
        # Build legal analysis response
        response = SubcastLegalResponse(
            subcast_legal_analysis=evaluation_result["subcast_legal_analysis"]
        )
        
        logger.info(f"Legal analysis completed for {request.applicant_profile.get('application_id')}")
        
        return response
        
    except ValueError as e:
        logger.warning(f"Invalid request: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Legal analysis failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Legal analysis failed: {str(e)}")

@app.post("/subcast/evaluate-old")
async def evaluate_subcast_eligibility_old(request: SubcastEvaluationRequest):
    """OLD: Legacy endpoint with technical scoring (for backward compatibility) (Corresponds to /evaluate in my previous version)"""
    try:
        if not hybrid_matcher:
            raise HTTPException(status_code=503, detail="Services not initialized")
        
        logger.info(f"Evaluating {request.applicant_profile.get('application_id')} for {request.claimed_subcast} - OLD SCORING")
        
        # Use old evaluation method
        evaluation_result = hybrid_matcher.evaluate_applicant_old(
            applicant_profile=request.applicant_profile,
            validation_report=request.validation_report,
            claimed_subcast=request.claimed_subcast
        )
        
        # Build old response
        response = SubcastEvaluationResponse(
            subcast_evaluation_report=evaluation_result["subcast_evaluation_report"],
            admin_decision_summary=evaluation_result["admin_decision_summary"]
        )
        
        logger.info(f"Old evaluation completed: {evaluation_result['subcast_evaluation_report']['scores']['final_percentage']}% - {evaluation_result['subcast_evaluation_report']['recommendation']['decision']}")
        
        return response
        
    except ValueError as e:
        logger.warning(f"Invalid request: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Evaluation failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Evaluation failed: {str(e)}")

@app.post("/draft/upload")
async def upload_draft_analysis(file: UploadFile = File(...)):
    """
    NEW: Upload a Word document and analyze it for caste certificate legal precedents
    
    Accepts .docx files only and returns legal analysis with supporting/contradicting cases
    """
    
    # Validate file type
    if not file.filename.endswith('.docx'):
        raise HTTPException(status_code=400, detail="Only .docx files are supported")
    
    # Check file size (limit to 10MB)
    if file.size and file.size > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File too large. Maximum size is 10MB")
    
    temp_file_path = None
    try:
        if not hybrid_matcher:
            raise HTTPException(status_code=503, detail="Services not initialized")
        
        # Read file content first
        content = await file.read()
        
        # Save to temporary file with proper binary mode
        temp_file_path = tempfile.mktemp(suffix='.docx')
        with open(temp_file_path, 'wb') as temp_file:
            temp_file.write(content)
        
        # Verify file exists and has content
        if not os.path.exists(temp_file_path):
            raise HTTPException(status_code=400, detail="Failed to save uploaded file")
        
        if os.path.getsize(temp_file_path) == 0:
            raise HTTPException(status_code=400, detail="Uploaded file is empty")
        
        # Extract text from document
        extracted_text = extract_text_from_docx(temp_file_path)
        
        if not extracted_text.strip():
            raise HTTPException(status_code=400, detail="No text found in the document")
        
        logger.info(f"Analyzing uploaded draft document for caste detection")
        
        # Analyze draft using existing logic
        analysis_result = hybrid_matcher.analyze_draft(extracted_text)
        
        logger.info(f"Draft analysis completed for detected caste")
        return JSONResponse(content=analysis_result)



    except HTTPException:
        # Re-raise HTTP exceptions
        raise
    except Exception as e:
        logger.error(f"Draft analysis failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(e)}")
    finally:
        # Clean up temp file
        if temp_file_path and os.path.exists(temp_file_path):
            try:
                os.unlink(temp_file_path)
            except:
                pass  # Ignore cleanup errors

@app.post("/debug/upload")
async def debug_upload(file: UploadFile = File(...)):
    """Debug endpoint to test file upload without Word processing"""
    temp_file_path = None
    try:
        content = await file.read()
        
        # Save to temporary file
        temp_file_path = tempfile.mktemp(suffix='.docx')
        with open(temp_file_path, 'wb') as temp_file:
            temp_file.write(content)
        
        # Check file info
        file_size = os.path.getsize(temp_file_path)
        file_exists = os.path.exists(temp_file_path)
        
        return {
            "original_filename": file.filename,
            "content_length": len(content),
            "temp_file_path": temp_file_path,
            "temp_file_exists": file_exists,
            "temp_file_size": file_size,
            "status": "file_saved_successfully"
        }
        
    except Exception as e:
        return {
            "error": str(e),
            "temp_file_path": temp_file_path if 'temp_file_path' in locals() else None
        }
    finally:
        if temp_file_path and os.path.exists(temp_file_path):
            os.unlink(temp_file_path)

@app.post("/draft/analyze")
async def analyze_draft(draft_text: str = Form(...)):
    """Legacy endpoint: Analyze draft text directly (for backward compatibility)"""
    try:
        if not hybrid_matcher:
            raise HTTPException(status_code=503, detail="Services not initialized")
        
        logger.info(f"Analyzing draft text for caste detection")
        
        # Analyze draft using new method
        analysis_result = hybrid_matcher.analyze_draft(draft_text)
        
        logger.info(f"Draft analysis completed for detected caste")
        return analysis_result
        
    except ValueError as e:
        logger.warning(f"Draft analysis failed: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Draft analysis failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(e)}")

@app.get("/subcast/rules/{subcast_id}")
async def get_subcast_rules(subcast_id: str):
    """Get detailed rules for a specific subcast"""
    try:
        if not hybrid_matcher or not hybrid_matcher.config:
            raise HTTPException(status_code=503, detail="Configuration not loaded")
        
        if subcast_id not in hybrid_matcher.config['subcasts']:
            raise HTTPException(status_code=404, detail=f"Subcast {subcast_id} not found")
        
        subcast_config = hybrid_matcher.config['subcasts'][subcast_id]
        
        return {
            "subcast_id": subcast_id,
            "config": subcast_config,
            "retrieved_at": datetime.utcnow().isoformat()
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to retrieve rules for {subcast_id}: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/subcast/rules")
async def list_available_subcasts():
    """List all available subcasts"""
    try:
        if not hybrid_matcher or not hybrid_matcher.config:
            raise HTTPException(status_code=503, detail="Configuration not loaded")
        
        subcasts = {}
        for subcast_id, config in hybrid_matcher.config['subcasts'].items():
            subcasts[subcast_id] = {
                "name": config.get('name'),
                "state": config.get('state'),
                "category": config.get('category'),
                "critical_documents": len(config.get('critical_documents', {})),
                "supporting_documents": len(config.get('supporting_documents', {}))
            }
        
        return {
            "available_subcasts": subcasts,
            "total_count": len(subcasts),
            "retrieved_at": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Failed to list subcasts: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/legal/precedents/{subcast_id}")
async def get_legal_precedents(subcast_id: str):
    """NEW: Get legal precedents for a specific subcast"""
    try:
        if not hybrid_matcher or not hybrid_matcher.legal_precedent_service.is_initialized:
            raise HTTPException(status_code=503, detail="Legal precedent service not initialized")
        
        precedents = hybrid_matcher.legal_precedent_service.precedent_database.get(subcast_id)
        if not precedents:
            raise HTTPException(status_code=404, detail=f"No precedents found for subcast {subcast_id}")
        
        return {
            "subcast_id": subcast_id,
            "precedents": precedents,
            "retrieved_at": datetime.utcnow().isoformat()
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to retrieve precedents for {subcast_id}: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/admin/dashboard/{application_id}")
async def get_admin_dashboard(application_id: str):
    """Get admin-friendly dashboard for an application (Pending Implementation)"""
    return {
        "message": "Admin dashboard endpoint - implementation pending",
        "application_id": application_id,
        "note": "This would contain formatted reports for administrative review with legal precedents"
    }

@app.post("/subcast/batch-evaluate")
async def batch_evaluate(requests: List[SubcastEvaluationRequest]):
    """Batch evaluation endpoint with legal analysis (Pending Implementation)"""
    return {
        "message": "Batch legal analysis endpoint - implementation pending",
        "request_count": len(requests),
        "note": "This would process multiple applications simultaneously with legal precedent matching"
    }

@app.get("/database/stats")
async def get_database_statistics():
    """Get statistics about ChromaDB and legal precedent database"""
    try:
        if not hybrid_matcher:
            raise HTTPException(status_code=503, detail="Services not initialized")
        
        chromadb_stats = hybrid_matcher.chromadb_service.get_collection_stats()
        
        legal_stats = {
            "total_subcasts": len(hybrid_matcher.legal_precedent_service.precedent_database),
            "total_cases": sum(
                len(subcast_data.get("cases", []))
                for subcast_data in hybrid_matcher.legal_precedent_service.precedent_database.values()
            ),
            "service_initialized": hybrid_matcher.legal_precedent_service.is_initialized
        }
        
        return {
            "chromadb": chromadb_stats,
            "legal_precedents": legal_stats,
            "retrieved_at": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Failed to get database stats: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/database/reload-rules")
async def reload_subcast_rules(background_tasks: BackgroundTasks):
    """Reload subcast rules and legal precedents"""
    try:
        if not hybrid_matcher:
            raise HTTPException(status_code=503, detail="Services not initialized")
        
        # Note: This uses the original approach from your "prev file"
        def reload_rules():
            config_path = os.getenv("SUBCAST_CONFIG_PATH", "./config/subcast_rules.yaml")
            hybrid_matcher.chromadb_service.load_subcast_rules(config_path)
            hybrid_matcher.legal_precedent_service.initialize()
            logger.info("Subcast rules and legal precedents reloaded successfully")
        
        background_tasks.add_task(reload_rules)
        
        return {
            "message": "Rule and precedent reload initiated",
            "status": "processing",
            "timestamp": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Failed to reload rules: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


# Error handlers
@app.exception_handler(404)
async def not_found_handler(request, exc):
    return JSONResponse(
        status_code=404,
        content={
            "error": "Resource not found",
            "detail": str(exc.detail) if hasattr(exc, 'detail') else "The requested resource was not found",
            "timestamp": datetime.utcnow().isoformat()
        }
    )

@app.exception_handler(500)
async def internal_error_handler(request, exc):
    logger.error(f"Internal server error: {str(exc)}")
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "detail": "An unexpected error occurred",
            "timestamp": datetime.utcnow().isoformat()
        }
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host=os.getenv("API_HOST", "0.0.0.0"),
        port=int(os.getenv("API_PORT", "8002")),
        reload=True
    )