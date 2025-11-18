#!/usr/bin/env python3
"""
Test script to debug server issues
"""
import os
import json

def test_data_file_access():
    """Test if data file can be accessed from different paths"""
    test_paths = [
        "kg_rag/data/bps_vector_metadata_indobert.json",
        "data/bps_vector_metadata_indobert.json",
        os.path.join("kg_rag", "data", "bps_vector_metadata_indobert.json"),
        os.path.join("data", "bps_vector_metadata_indobert.json")
    ]
    
    print(f"Current working directory: {os.getcwd()}")
    print("\nTesting data file paths:")
    
    for path in test_paths:
        exists = os.path.exists(path)
        abs_path = os.path.abspath(path)
        print(f"  {path:<50} -> {'✅ EXISTS' if exists else '❌ NOT FOUND'}")
        print(f"    Absolute: {abs_path}")
        
        if exists:
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    print(f"    ✅ Successfully loaded {len(data)} records")
                    return path
            except Exception as e:
                print(f"    ❌ Error loading: {e}")
        print()
    
    return None

def test_server_imports():
    """Test if server can import required modules"""
    print("Testing server imports:")
    try:
        from kg_rag.kg_query import BPSEntityExtractor
        print("  ✅ kg_query import: OK")
        
        extractor = BPSEntityExtractor()
        print("  ✅ BPSEntityExtractor: OK")
        
        entities = extractor.extract_entities("test jakarta 2020")
        print(f"  ✅ Entity extraction: {len(entities)} entities found")
        
        return True
    except Exception as e:
        print(f"  ❌ Import error: {e}")
        return False

if __name__ == "__main__":
    print("🔧 SERVER DEBUG TEST")
    print("=" * 50)
    
    # Test 1: Data file access
    working_path = test_data_file_access()
    
    # Test 2: Module imports  
    imports_ok = test_server_imports()
    
    print("\n📋 SUMMARY:")
    print("=" * 50)
    if working_path and imports_ok:
        print("🎉 All tests passed! Server should work.")
        print(f"✅ Working data path: {working_path}")
        print("✅ All imports successful")
        print("\nTry starting server with:")
        print("  python kg_rag/working_server.py")
    else:
        print("⚠️  Issues detected:")
        if not working_path:
            print("❌ Data file path issues")
        if not imports_ok:
            print("❌ Import problems")    
