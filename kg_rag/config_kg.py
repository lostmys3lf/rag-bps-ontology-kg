"""
Configuration module for Knowledge Graph RAG system
Contains settings for Neo4j, OpenAI, and system parameters
"""

import os
from typing import Optional
try:
    from pydantic_settings import BaseSettings
except ImportError:
    from pydantic import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    """Configuration settings for the KG RAG system"""
    
    # Application settings
    app_name: str = "BPS Knowledge Graph RAG System"
    version: str = "2.2"
    debug: bool = False
    port: int = Field(default=5000, description="Port for FastAPI server")
    
    # Neo4j Database Configuration
    neo4j_uri: str = Field(default="bolt://localhost:7687", description="Neo4j connection URI")
    neo4j_username: str = Field(default="neo4j", description="Neo4j username")
    neo4j_password: str = Field(default="password", description="Neo4j password")
    neo4j_database: str = Field(default="bps_kg", description="Neo4j database name")    # OpenAI Configuration
    openai_api_key: Optional[str] = Field(default=None, description="OpenAI API key")
    openai_model: str = Field(default="gpt-4.1-mini", description="OpenAI model to use")
    openai_max_tokens: int = Field(default=2000, description="Maximum tokens for OpenAI responses")
    openai_temperature: float = Field(default=0.2, description="Temperature for OpenAI responses")
    
    # Knowledge Graph Settings
    kg_similarity_threshold: float = Field(default=0.7, description="Similarity threshold for KG queries")
    kg_max_depth: int = Field(default=3, description="Maximum depth for graph traversal")
    kg_max_nodes: int = Field(default=50, description="Maximum nodes to return in queries")
    
    # Data paths
    data_path: str = Field(default="./data/bps_vector_metadata_indobert.json", description="Path to BPS data")
    
    # Entity extraction settings
    entity_extraction_model: str = Field(default="indobenchmark/indobert-base-p1", description="Model for entity extraction")
    embedding_dimension: int = Field(default=768, description="Embedding dimension")
    
    # RAG settings
    rag_top_k: int = Field(default=5, description="Top K documents to retrieve")
    rag_context_window: int = Field(default=4000, description="Context window size for RAG")
    
    class Config:
        env_file = ".env"
        case_sensitive = False


# Global settings instance
settings = Settings()


def get_neo4j_config() -> dict:
    """Get Neo4j connection configuration"""
    return {
        "uri": settings.neo4j_uri,
        "username": settings.neo4j_username,
        "password": settings.neo4j_password,
        "database": settings.neo4j_database
    }


def get_openai_config() -> dict:
    """Get OpenAI configuration"""
    return {
        "api_key": settings.openai_api_key,
        "model": settings.openai_model,
        "max_tokens": settings.openai_max_tokens,
        "temperature": settings.openai_temperature
    }


def get_kg_config() -> dict:
    """Get Knowledge Graph configuration"""
    return {
        "similarity_threshold": settings.kg_similarity_threshold,
        "max_depth": settings.kg_max_depth,
        "max_nodes": settings.kg_max_nodes
    }


# Environment validation
def validate_environment():
    """Validate required environment variables and configurations"""
    errors = []
    
    if not settings.openai_api_key:
        errors.append("OpenAI API key not configured. Set OPENAI_API_KEY environment variable.")
    
    if not os.path.exists(settings.data_path):
        errors.append(f"Data file not found: {settings.data_path}")
    
    if errors:
        print("⚠️  Configuration warnings:")
        for error in errors:
            print(f"   - {error}")
        print("   System will work with limited functionality.")
    else:
        print("✅ Configuration validated successfully")
    
    return len(errors) == 0


if __name__ == "__main__":
    print(f"🔧 {settings.app_name} v{settings.version}")
    print(f"📊 Data path: {settings.data_path}")
    print(f"🔗 Neo4j URI: {settings.neo4j_uri}")
    print(f"🚀 Server port: {settings.port}")
    validate_environment()
