"""
Production Configuration for BPS Indonesia RAG QA System
IndoBERT-based embedding pipeline settings
"""

import os
from typing import Dict, Any

# Model Configuration
INDOBERT_MODEL_CONFIG = {
    "model_name": "indobenchmark/indobert-base-p1",  # Validated working model
    "max_length": 512,
    "batch_size": 16,
    "embedding_dimension": 768,
    "device": "auto",  # auto-detect cuda/cpu
    "trust_remote_code": False,
    "use_fast_tokenizer": True
}

# FAISS Index Configuration
FAISS_CONFIG = {
    "index_type": "IP",  # Inner Product (cosine similarity)
    "normalize_vectors": True,
    "index_filename": "bps_vector_indobert.index",
    "metadata_filename": "bps_vector_metadata_indobert.json"
}

# Data Processing Configuration
PREPROCESSING_CONFIG = {
    "min_text_length": 10,
    "similarity_threshold": 0.9,  # for deduplication
    "enable_augmentation": True,
    "enable_qa_generation": True,
    "max_entries_per_batch": 1000
}

# RAG Service Configuration
RAG_CONFIG = {
    "default_top_k": 3,
    "similarity_threshold": 0.6,
    "max_context_length": 2000,
    "enable_reranking": False
}

# File Paths
DATA_CONFIG = {
    "data_directory": os.path.join(os.path.dirname(os.path.dirname(__file__)), "data"),
    "raw_data_file": "dataset_bps.jsonl",
    "processed_data_file": "dataset_bps_processed.jsonl",
    "index_file": "bps_vector_indobert.index",
    "metadata_file": "bps_vector_metadata_indobert.json"
}

# API Configuration
API_CONFIG = {
    "host": "0.0.0.0",
    "port": 8000,
    "reload": False,  # Set to True for development
    "cors_origins": ["*"],
    "max_request_size": 1024 * 1024,  # 1MB
    "timeout": 30.0
}

# LLM Configuration
LLM_CONFIG = {
    "model": "gpt-4o",
    "temperature": 0.7,
    "max_tokens": 1000,
    "timeout": 30.0
}

def get_data_paths() -> Dict[str, str]:
    """Get absolute paths for data files"""
    base_dir = DATA_CONFIG["data_directory"]
    
    return {
        "data_dir": base_dir,
        "index_path": os.path.join(base_dir, DATA_CONFIG["index_file"]),
        "metadata_path": os.path.join(base_dir, DATA_CONFIG["metadata_file"]),
        "raw_data_path": os.path.join(base_dir, DATA_CONFIG["raw_data_file"]),
        "processed_data_path": os.path.join(base_dir, DATA_CONFIG["processed_data_file"])
    }

def validate_config() -> Dict[str, Any]:
    """Validate configuration and return status"""
    paths = get_data_paths()
    
    validation = {
        "config_valid": True,
        "data_dir_exists": os.path.exists(paths["data_dir"]),
        "index_exists": os.path.exists(paths["index_path"]),
        "metadata_exists": os.path.exists(paths["metadata_path"]),
        "model_name": INDOBERT_MODEL_CONFIG["model_name"],
        "embedding_dim": INDOBERT_MODEL_CONFIG["embedding_dimension"]
    }
    
    # Check if required files exist
    if not validation["index_exists"] or not validation["metadata_exists"]:
        validation["config_valid"] = False
        validation["missing_files"] = []
        
        if not validation["index_exists"]:
            validation["missing_files"].append(paths["index_path"])
        
        if not validation["metadata_exists"]:
            validation["missing_files"].append(paths["metadata_path"])
    
    return validation

# Environment-specific overrides
def get_environment_config() -> Dict[str, Any]:
    """Get environment-specific configuration overrides"""
    env = os.getenv("ENVIRONMENT", "development")
    
    if env == "production":
        return {
            "api": {**API_CONFIG, "reload": False, "cors_origins": ["https://your-domain.com"]},
            "rag": {**RAG_CONFIG, "similarity_threshold": 0.7},  # Higher threshold for production
            "preprocessing": {**PREPROCESSING_CONFIG, "enable_qa_generation": False}  # Skip QA gen in prod
        }
    elif env == "testing":
        return {
            "api": {**API_CONFIG, "port": 8001},
            "rag": {**RAG_CONFIG, "default_top_k": 1},
            "indobert": {**INDOBERT_MODEL_CONFIG, "batch_size": 4}  # Smaller batch for testing
        }
    else:  # development
        return {
            "api": {**API_CONFIG, "reload": True},
            "rag": RAG_CONFIG,
            "indobert": INDOBERT_MODEL_CONFIG,
            "preprocessing": PREPROCESSING_CONFIG
        }

# Configuration summary for logging
def get_config_summary() -> str:
    """Get a summary of current configuration"""
    paths = get_data_paths()
    validation = validate_config()
    
    summary = f"""
BPS Indonesia RAG QA System - Configuration Summary
===================================================

Model Configuration:
- IndoBERT Model: {INDOBERT_MODEL_CONFIG['model_name']}
- Embedding Dimension: {INDOBERT_MODEL_CONFIG['embedding_dimension']}
- Max Length: {INDOBERT_MODEL_CONFIG['max_length']}
- Batch Size: {INDOBERT_MODEL_CONFIG['batch_size']}

Data Paths:
- Data Directory: {paths['data_dir']}
- Index File: {paths['index_path']}
- Metadata File: {paths['metadata_path']}

Validation Status:
- Configuration Valid: {validation['config_valid']}
- Index Exists: {validation['index_exists']}
- Metadata Exists: {validation['metadata_exists']}

RAG Settings:
- Default Top-K: {RAG_CONFIG['default_top_k']}
- Similarity Threshold: {RAG_CONFIG['similarity_threshold']}

API Settings:
- Host: {API_CONFIG['host']}
- Port: {API_CONFIG['port']}
- Reload: {API_CONFIG['reload']}
"""
    
    if not validation['config_valid']:
        summary += f"\nWARNING: Missing required files:\n"
        for file in validation.get('missing_files', []):
            summary += f"  - {file}\n"
        summary += "\nRun the embedding generation notebook to create missing files.\n"
    
    return summary
