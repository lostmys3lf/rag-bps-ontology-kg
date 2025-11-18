from pydantic import BaseModel
from typing import List, Dict, Any, Optional


class QueryRequest(BaseModel):
    """Request model for the query endpoint."""
    question: str
    top_k: int = 3
    similarity_threshold: float = 0.3  # Increased threshold for better quality results


class QueryResponse(BaseModel):
    """Response model for the query endpoint."""
    answer: str
    contexts: List[Dict[str, Any]]
    source_documents: List[str]
    metadata: Optional[Dict[str, Any]] = None