"""
FastAPI main application for Knowledge Graph RAG system
Provides REST API endpoints for querying BPS data using Knowledge Graph
"""

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel
from typing import Dict, Any, Optional
import uvicorn
import logging
import json
import os
from datetime import datetime
import socket
from contextlib import asynccontextmanager

# Import our modules
from config_kg import settings, validate_environment, get_neo4j_config, get_openai_config
from kg_etl import BPSKnowledgeGraphETL
from kg_query import KnowledgeGraphQuery
from llm_service_kg import KnowledgeGraphLLMService

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Global variables for services
kg_query_engine: Optional[KnowledgeGraphQuery] = None
llm_service: Optional[KnowledgeGraphLLMService] = None
etl_pipeline: Optional[BPSKnowledgeGraphETL] = None


class QueryRequest(BaseModel):
    """Request model for KG query"""
    question: str
    max_results: Optional[int] = 10
    include_reasoning: Optional[bool] = True


class QueryResponse(BaseModel):
    """Response model for KG query"""
    answer: str
    confidence: float
    reasoning: Dict[str, Any]
    sources: list
    visualizations: Dict[str, Any]
    metadata: Dict[str, Any]
    timestamp: str


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager for startup and shutdown"""
    # Startup
    logger.info("🚀 Starting Knowledge Graph RAG System...")
    
    # Validate environment
    validate_environment()
    
    # Initialize services
    await initialize_services()
    
    yield
    
    # Shutdown
    logger.info("🛑 Shutting down Knowledge Graph RAG System...")


app = FastAPI(
    title=settings.app_name,
    version=settings.version,
    description="Knowledge Graph-based RAG system for BPS Indonesia statistical data",
    lifespan=lifespan
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify actual origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files
if os.path.exists("ui"):
    app.mount("/static", StaticFiles(directory="ui"), name="static")


async def initialize_services():
    """Initialize all services during startup"""
    global kg_query_engine, llm_service, etl_pipeline
    
    try:
        logger.info("🔧 Initializing services...")
        
        # Initialize ETL pipeline
        logger.info("📊 Initializing ETL pipeline...")
        etl_pipeline = BPSKnowledgeGraphETL(settings.data_path)
        
        # Run ETL to build knowledge graph
        logger.info("🔄 Building Knowledge Graph...")
        try:
            graph = etl_pipeline.run_etl(neo4j_config=get_neo4j_config())
        except Exception as e:
            logger.warning(f"⚠️  Neo4j connection failed, using NetworkX only: {e}")
            graph = etl_pipeline.run_etl()
        
        # Initialize KG query engine
        logger.info("🔍 Initializing Knowledge Graph query engine...")
        kg_query_engine = KnowledgeGraphQuery(graph)
        
        # Initialize LLM service
        openai_config = get_openai_config()
        if openai_config['api_key']:
            logger.info("🤖 Initializing LLM service...")
            llm_service = KnowledgeGraphLLMService(
                api_key=openai_config['api_key'],
                model=openai_config['model'],
                max_tokens=openai_config['max_tokens'],
                temperature=openai_config['temperature']
            )
        else:
            logger.warning("⚠️  OpenAI API key not configured. LLM service will be disabled.")
        
        logger.info("✅ All services initialized successfully!")
        
        # Print statistics
        if etl_pipeline:
            stats = etl_pipeline.get_statistics()
            logger.info(f"📈 Knowledge Graph: {stats['total_nodes']} nodes, {stats['total_relationships']} relationships")
    
    except Exception as e:
        logger.error(f"❌ Failed to initialize services: {e}")
        raise


def find_available_port(start_port: int = 5000, max_attempts: int = 100) -> int:
    """Find an available port starting from start_port"""
    for port in range(start_port, start_port + max_attempts):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
                sock.bind(('', port))
                return port
        except OSError:
            continue
    
    raise RuntimeError(f"No available port found in range {start_port}-{start_port + max_attempts}")


@app.get("/", response_class=HTMLResponse)
async def serve_frontend():
    """Serve the frontend HTML"""
    html_path = os.path.join("ui", "index.html")
    
    if os.path.exists(html_path):
        with open(html_path, "r", encoding="utf-8") as f:
            return HTMLResponse(content=f.read())
    
    # Fallback HTML if ui directory doesn't exist
    return HTMLResponse(content="""
    <!DOCTYPE html>
    <html>
    <head>
        <title>BPS Knowledge Graph RAG</title>
        <style>
            body { font-family: Arial, sans-serif; margin: 40px; }
            .container { max-width: 800px; margin: 0 auto; }
            .status { padding: 20px; background: #f0f8ff; border-radius: 8px; }
        </style>
    </head>
    <body>
        <div class="container">
            <h1>🇮🇩 BPS Knowledge Graph RAG System</h1>
            <div class="status">
                <h2>System Ready</h2>
                <p>The Knowledge Graph RAG system is running. Use the API endpoints to query BPS data:</p>
                <ul>
                    <li><strong>POST /query-kg</strong> - Query the knowledge graph</li>
                    <li><strong>GET /health</strong> - Check system health</li>
                    <li><strong>GET /stats</strong> - View knowledge graph statistics</li>
                </ul>
                <p><a href="/docs">📚 API Documentation</a></p>
            </div>
        </div>
    </body>
    </html>
    """)


@app.post("/query-kg", response_model=QueryResponse)
async def query_knowledge_graph(request: QueryRequest):
    """
    Query the Knowledge Graph for BPS data
    
    Args:
        request: Query request containing the user's question
        
    Returns:
        QueryResponse with answer, reasoning, and metadata
    """
    logger.info(f"📥 Received query: {request.question}")
    
    if not kg_query_engine:
        raise HTTPException(status_code=503, detail="Knowledge Graph query engine not initialized")
    
    try:
        # Query the knowledge graph
        kg_result = kg_query_engine.query_graph(
            request.question, 
            max_results=request.max_results
        )
        
        if not kg_result.entities and not kg_result.relevant_nodes:
            return QueryResponse(
                answer="Maaf, tidak dapat menemukan data yang relevan untuk pertanyaan Anda. "
                       "Coba gunakan kata kunci seperti nama provinsi, indikator BPS (IPM, kemiskinan, pengangguran), atau tahun.",
                confidence=0.0,
                reasoning={
                    "kg_reasoning": "Tidak ada entitas yang dapat diekstraksi dari pertanyaan",
                    "entities_found": {},
                    "paths_explored": 0,
                    "data_points_used": 0
                },
                sources=[],
                visualizations={
                    "paths": [],
                    "entity_types": [],
                    "confidence_score": 0.0
                },
                metadata={"query_processed": True, "fallback_response": True},
                timestamp=datetime.now().isoformat()
            )
        
        # Generate LLM response if service is available
        if llm_service:
            llm_response = llm_service.generate_response(request.question, kg_result)
            
            # Format for UI
            formatted_response = llm_service.format_response_for_ui(llm_response, kg_result)
            formatted_response['timestamp'] = datetime.now().isoformat()
            
            return QueryResponse(**formatted_response)
        
        else:
            # Fallback response without LLM
            logger.warning("⚠️  LLM service not available, generating fallback response")
            
            # Extract information from KG result
            answer_parts = []
            sources = set()
            
            # Find relevant measurements
            measurements = [
                node for node in kg_result.relevant_nodes 
                if node.get('node_type') == 'Measurement'
            ]
            
            if measurements:
                answer_parts.append("Berdasarkan data BPS yang ditemukan:")
                for measurement in measurements[:5]:
                    indicator = measurement.get('indicator', 'Indikator')
                    province = measurement.get('province', 'Daerah')
                    year = measurement.get('year', 'Tahun')
                    value = measurement.get('value', 'Nilai')
                    answer_parts.append(f"• {indicator} di {province} tahun {year}: {value}")
            
            # Collect sources
            for node in kg_result.relevant_nodes:
                if node.get('node_type') == 'Source' and 'name' in node:
                    sources.add(node['name'])
                elif 'sumber' in node:
                    sources.add(node['sumber'])
            
            fallback_answer = "\n".join(answer_parts) if answer_parts else "Data ditemukan tetapi perlu analisis lebih lanjut."
            
            # Entity summary
            entity_summary = {}
            for entity in kg_result.entities:
                if entity.entity_type not in entity_summary:
                    entity_summary[entity.entity_type] = []
                entity_summary[entity.entity_type].append(entity.text)
            
            return QueryResponse(
                answer=fallback_answer,
                confidence=kg_result.confidence,
                reasoning={
                    "kg_reasoning": kg_result.reasoning_path,
                    "entities_found": entity_summary,
                    "paths_explored": len(kg_result.graph_paths),
                    "data_points_used": len(kg_result.relevant_nodes)
                },
                sources=list(sources),
                visualizations={
                    "paths": [],
                    "entity_types": list(entity_summary.keys()),
                    "confidence_score": kg_result.confidence
                },
                metadata={"query_processed": True, "llm_available": False},
                timestamp=datetime.now().isoformat()
            )
    
    except Exception as e:
        logger.error(f"❌ Error processing query: {e}")
        raise HTTPException(status_code=500, detail=f"Error processing query: {str(e)}")


@app.get("/health")
async def health_check():
    """Check system health"""
    health_status = {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "services": {}
    }
    
    # Check KG query engine
    if kg_query_engine:
        health_status["services"]["kg_query_engine"] = "operational"
    else:
        health_status["services"]["kg_query_engine"] = "not_initialized"
        health_status["status"] = "degraded"
    
    # Check LLM service
    if llm_service:
        llm_health = llm_service.health_check()
        health_status["services"]["llm_service"] = llm_health["status"]
        if llm_health["status"] != "healthy":
            health_status["status"] = "degraded"
    else:
        health_status["services"]["llm_service"] = "not_configured"
    
    # Check ETL pipeline
    if etl_pipeline:
        health_status["services"]["etl_pipeline"] = "operational"
    else:
        health_status["services"]["etl_pipeline"] = "not_initialized"
        health_status["status"] = "degraded"
    
    return health_status


@app.get("/stats")
async def get_statistics():
    """Get Knowledge Graph statistics"""
    if not etl_pipeline:
        raise HTTPException(status_code=503, detail="ETL pipeline not initialized")
    
    try:
        stats = etl_pipeline.get_statistics()
        
        # Add service information
        stats["services"] = {
            "kg_query_engine": kg_query_engine is not None,
            "llm_service": llm_service is not None,
            "etl_pipeline": etl_pipeline is not None
        }
        
        stats["timestamp"] = datetime.now().isoformat()
        
        return stats
    
    except Exception as e:
        logger.error(f"❌ Error getting statistics: {e}")
        raise HTTPException(status_code=500, detail=f"Error getting statistics: {str(e)}")


@app.get("/config")
async def get_configuration():
    """Get system configuration (without sensitive data)"""
    return {
        "app_name": settings.app_name,
        "version": settings.version,
        "port": settings.port,
        "data_path": settings.data_path,
        "kg_settings": {
            "similarity_threshold": settings.kg_similarity_threshold,
            "max_depth": settings.kg_max_depth,
            "max_nodes": settings.kg_max_nodes
        },
        "openai_configured": bool(settings.openai_api_key),
        "neo4j_configured": bool(settings.neo4j_uri),
        "timestamp": datetime.now().isoformat()
    }


if __name__ == "__main__":
    try:
        # Find available port
        available_port = find_available_port(settings.port)
        
        if available_port != settings.port:
            logger.info(f"⚠️  Port {settings.port} not available, using port {available_port}")
        else:
            logger.info(f"🚀 Starting server on port {available_port}")
        
        # Run the application
        uvicorn.run(
            "main:app",
            host="0.0.0.0",
            port=available_port,
            reload=settings.debug,
            log_level="info"
        )
    
    except KeyboardInterrupt:
        logger.info("👋 Server stopped by user")
    except Exception as e:
        logger.error(f"❌ Failed to start server: {e}")
        raise
