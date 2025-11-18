import os
from pathlib import Path
from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware
import logging

from .models import QueryRequest, QueryResponse
from .rag_service_indobert import IndoBERTRAGService
from .llm_service import LLMService
from .config import get_data_paths, get_config_summary, validate_config, API_CONFIG, RAG_CONFIG

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="BPS Indonesia RAG QA System",
    description="Intelligent Question-Answering system for BPS Indonesia data using IndoBERT embeddings",
    version="2.0.0"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=API_CONFIG["cors_origins"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Get current directory and setup paths
current_dir = Path(__file__).parent
static_dir = current_dir / "static"
templates_dir = current_dir / "templates"

# Mount static files
app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")
logger.info(f"Static files mounted from: {static_dir}")

# Setup templates
templates = Jinja2Templates(directory=str(templates_dir))
logger.info(f"Templates loaded from: {templates_dir}")

# Validate configuration on startup
config_validation = validate_config()
if not config_validation["config_valid"]:
    logger.error("Configuration validation failed!")
    logger.error(get_config_summary())
else:
    logger.info("Configuration validated successfully")
    logger.info(get_config_summary())

# Get data paths
paths = get_data_paths()

# Initialize services with error handling
try:
    rag_service = IndoBERTRAGService(
        index_path=paths["index_path"],
        metadata_path=paths["metadata_path"],
        model_name="indobenchmark/indobert-base-p1"
    )
    logger.info("RAG service initialized successfully")
except Exception as e:
    logger.error(f"Failed to initialize RAG service: {str(e)}")
    rag_service = None

try:
    llm_service = LLMService()
    logger.info("LLM service initialized successfully")
except Exception as e:
    logger.error(f"Failed to initialize LLM service: {str(e)}")
    llm_service = None

# Serve static files (for UI)
# Comment out until directory is created to avoid errors
# app.mount("/static", StaticFiles(directory="app/static"), name="static")

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    status = {
        "status": "healthy",
        "services": {
            "rag_service": rag_service is not None,
            "llm_service": llm_service is not None
        },
        "config": config_validation
    }
    
    if rag_service:
        try:
            model_info = rag_service.get_model_info()
            status["model_info"] = model_info
        except Exception as e:
            status["model_info"] = {"error": str(e)}
    
    return status

@app.get("/")
async def homepage(request: Request):
    """Serve the main application page using Jinja2 template"""
    return templates.TemplateResponse("index.html", {"request": request})

@app.post("/query", response_model=QueryResponse)
async def query(request: QueryRequest):
    """
    Query the BPS Indonesia knowledge base using IndoBERT embeddings
    
    Args:
        request: Query request containing question and parameters
        
    Returns:
        Response with answer, contexts, and source documents
    """
    try:
        # Validate services are available
        if not rag_service:
            raise HTTPException(status_code=503, detail="RAG service unavailable. Check if embedding files exist.")
        
        if not llm_service:
            raise HTTPException(status_code=503, detail="LLM service unavailable. Check API configuration.")        
        # Validate input
        if not request.question or not request.question.strip():
            raise HTTPException(status_code=400, detail="Question cannot be empty")
        
        if len(request.question) > 1000:
            raise HTTPException(status_code=400, detail="Question too long (max 1000 characters)")
        
        logger.info(f"Processing query: {request.question[:100]}...")
        
        # Check if this is a comparison query and use appropriate search method
        is_comparison = any(word in request.question.lower() for word in ['bandingkan', 'perbandingan', 'versus', 'vs'])
        
        # Search for relevant contexts using IndoBERT embeddings with better threshold
        # Use higher default threshold for better quality results
        threshold = max(request.similarity_threshold, 0.2)  # Ensure minimum quality threshold        
        if is_comparison:
            # Use specialized comparison search for better entity coverage
            detailed_contexts = rag_service.search_for_comparison(
                query=request.question,
                top_k=min(request.top_k, 6),  # Allow more contexts for comparison
                threshold=threshold
            )
            logger.info(f"Using comparison search for query: {request.question}")
        else:
            detailed_contexts = rag_service.search_detailed(
                query=request.question,
                top_k=min(request.top_k, 5),  # Limit to max 5 contexts for better focus
                threshold=threshold
            )
        
        logger.info(f"Found {len(detailed_contexts)} relevant contexts with threshold {threshold}")
        
        # Filter contexts for even better quality
        high_quality_contexts = [
            ctx for ctx in detailed_contexts 
            if ctx["score"] > 0.15 and len(ctx["content"].strip()) > 20
        ]        
        if not high_quality_contexts and detailed_contexts:
            # Fallback to original results if filtering removes everything
            high_quality_contexts = detailed_contexts[:3]
        
        logger.info(f"Using {len(high_quality_contexts)} high-quality contexts")
        
        # Extract contexts and source documents from detailed results
        contexts = []
        source_docs = []
        
        for ctx in high_quality_contexts:
            contexts.append({
                "text": ctx["content"],  # Use content from search_detailed
                "score": ctx["score"],
                "source": ctx["source"],
                "metadata": ctx["metadata"]
            })
            source_docs.append(ctx["source"])
        
        # Handle case when no relevant contexts are found
        if not contexts:
            return QueryResponse(
                answer="Maaf, saya tidak dapat menemukan informasi yang relevan untuk pertanyaan Anda dalam database BPS Indonesia. Silakan coba dengan kata kunci yang berbeda atau pertanyaan yang lebih spesifik.",
                contexts=[],
                source_documents=[],
                metadata={
                    "search_performed": True,
                    "contexts_found": 0,
                    "model_used": "indobenchmark/indobert-base-p1"
                }
            )
          # Generate an answer using the LLM with enhanced contexts
        answer = await llm_service.generate_answer(request.question, high_quality_contexts)
        
        # Add metadata about the search
        metadata = {
            "search_performed": True,
            "contexts_found": len(contexts),
            "high_quality_contexts": len(high_quality_contexts),
            "model_used": "indobenchmark/indobert-base-p1",
            "similarity_threshold": threshold,
            "original_threshold": request.similarity_threshold,
            "top_k": request.top_k
        }
        
        logger.info("Query processed successfully")
        
        return QueryResponse(
            answer=answer,
            contexts=contexts,
            source_documents=source_docs,
            metadata=metadata
        )
        
    except HTTPException:
        raise  # Re-raise HTTP exceptions
    except Exception as e:
        logger.error(f"Error processing query: {str(e)}")
        raise HTTPException(status_code=500, detail=f"An error occurred while processing your query: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app", 
        host=API_CONFIG["host"], 
        port=API_CONFIG["port"], 
        reload=API_CONFIG["reload"]
    )
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)