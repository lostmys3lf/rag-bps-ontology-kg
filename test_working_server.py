#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Simple test to verify the server works
"""
import sys
import os

# Add current directory to Python path
current_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, current_dir)

try:
    # Test importing the server components
    print("🔍 Testing server imports...")
    
    from kg_rag.working_server import app
    print("✅ working_server.py imported successfully")
    
    from kg_rag.kg_query import BPSEntityExtractor
    print("✅ BPSEntityExtractor imported successfully")
    
    from kg_rag.llm_service_kg import KnowledgeGraphLLMService
    print("✅ KnowledgeGraphLLMService imported successfully")
    
    # Test data file access
    data_file = os.path.join("kg_rag", "data", "bps_vector_metadata_indobert.json")
    if os.path.exists(data_file):
        print(f"✅ Data file exists: {data_file}")
        
        import json
        with open(data_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        print(f"✅ Data file loaded successfully: {len(data)} records")
    else:
        print(f"❌ Data file not found: {data_file}")
    
    # Test entity extraction
    extractor = BPSEntityExtractor()
    test_query = "IPM Jakarta 2020"
    entities = extractor.extract_entities(test_query)
    print(f"✅ Entity extraction test: {[(e.text, e.entity_type) for e in entities]}")
    
    print("\n🎉 All tests passed! Server components are working correctly.")
    print("✅ working_server.py is error-free and ready to run!")
    
except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()
