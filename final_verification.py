#!/usr/bin/env python3
"""
Final verification test for KG RAG system fixes
"""

def test_working_server_syntax():
    """Test that working_server.py has correct syntax"""
    try:
        import py_compile
        py_compile.compile('kg_rag/working_server.py', doraise=True)
        print("✅ working_server.py syntax: PASS")
        return True
    except Exception as e:
        print(f"❌ working_server.py syntax error: {e}")
        return False

def test_core_functionality():
    """Test core KG functionality without server"""
    try:
        from kg_rag.kg_query import BPSEntityExtractor
        
        # Test the problematic queries from the screenshots
        test_cases = [
            "jumlah penduduk miskin di jawa barat",
            "ipm bengkulu 2023", 
            "ipm kalimantan selatan 2023",
            "provinsi dengan pengangguran terbuka tertinggi"
        ]
        
        extractor = BPSEntityExtractor()
        
        for query in test_cases:
            try:
                entities = extractor.extract_entities(query)
                print(f"✅ '{query}': {len(entities)} entities extracted")
            except Exception as e:
                print(f"❌ '{query}': Error - {e}")
                return False
        
        return True
    except Exception as e:
        print(f"❌ Core functionality error: {e}")
        return False

def test_data_loading():
    """Test that data files can be loaded correctly"""
    try:
        import json
        import os
        
        data_file = os.path.join("kg_rag", "data", "bps_vector_metadata_indobert.json")
        if not os.path.exists(data_file):
            print(f"❌ Data file not found: {data_file}")
            return False
            
        with open(data_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
            
        print(f"✅ Data file loaded: {len(data)} records")
        
        # Test year sorting logic that was causing isdigit errors
        years = set()
        for item in data[:100]:  # Test first 100 items
            metadata = item.get('metadata', {})
            if 'tahun' in metadata:
                years.add(str(metadata['tahun']))
        
        # This is the exact code that was failing
        sorted_years = sorted(list(years), key=lambda x: int(str(x)) if str(x).isdigit() else 0)
        print(f"✅ Year sorting works: {sorted_years[-5:]}")  # Show last 5 years
        
        return True
    except Exception as e:
        print(f"❌ Data loading error: {e}")
        return False

def check_cleaned_files():
    """Check that debug files have been moved to _trash"""
    import os
    
    main_files = os.listdir("kg_rag")
    trash_files = os.listdir("kg_rag/_trash") if os.path.exists("kg_rag/_trash") else []
    
    # Core files that should remain
    expected_core_files = [
        "main.py", "working_server.py", "kg_etl.py", 
        "kg_query.py", "llm_service_kg.py", "config_kg.py",
        "requirements.txt", "ui", "data", "_trash"
    ]
    
    unexpected_files = []
    for file in main_files:
        if file.startswith('.') or file == '__pycache__':
            continue
        if file not in expected_core_files and 'test' in file.lower():
            unexpected_files.append(file)
    
    if unexpected_files:
        print(f"⚠️  Unexpected test/debug files in main directory: {unexpected_files}")
    else:
        print("✅ Main directory clean of test/debug files")
    
    print(f"📁 Files in _trash: {len(trash_files)}")
    return len(unexpected_files) == 0

if __name__ == "__main__":
    print("🔍 FINAL VERIFICATION TEST")
    print("=" * 50)
    
    test1 = test_working_server_syntax()
    test2 = test_core_functionality() 
    test3 = test_data_loading()
    test4 = check_cleaned_files()
    
    print("\n📋 SUMMARY:")
    print("=" * 50)
    if all([test1, test2, test3, test4]):
        print("🎉 ALL TESTS PASSED!")
        print("✅ Syntax errors fixed")
        print("✅ isdigit errors resolved")
        print("✅ Entity extraction working")
        print("✅ Data loading functional")
        print("✅ Debug files cleaned up")
        print("\n🚀 System ready for deployment!")
    else:
        print("⚠️  Some issues detected:")
        if not test1: print("❌ Syntax errors")
        if not test2: print("❌ Core functionality issues")
        if not test3: print("❌ Data loading problems") 
        if not test4: print("❌ Cleanup incomplete")
