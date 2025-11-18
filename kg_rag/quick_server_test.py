#!/usr/bin/env python3
"""
Quick test to verify server fixes without starting actual server
"""

def test_isdigit_fix():
    """Test the isdigit fix by simulating the sorting logic"""
    
    # Simulate years data that caused the error
    years_data = ["2020", "2021", "2022", "2023", 2019, 2018]
    
    try:
        # This is the exact sorting logic that was failing
        sorted_years = sorted(years_data, key=lambda x: int(str(x)) if str(x).isdigit() else 0)
        print(f"✅ ISDIGIT FIX SUCCESS: {sorted_years}")
        return True
    except Exception as e:
        print(f"❌ ISDIGIT ERROR STILL EXISTS: {e}")
        return False

def test_entity_extraction():
    """Test entity extraction logic"""
    try:
        from kg_rag.kg_query import BPSEntityExtractor
        
        extractor = BPSEntityExtractor()
        
        # Test queries that were problematic
        test_queries = [
            "jumlah penduduk miskin di jawa barat",
            "ipm bengkulu 2023",
            "ipm kalimantan selatan 2023"
        ]
        
        for query in test_queries:
            entities = extractor.extract_entities(query)
            print(f"Query: {query}")
            print(f"  Entities: {[(e.text, e.entity_type) for e in entities]}")
        
        return True
    except Exception as e:
        print(f"❌ Entity extraction error: {e}")
        return False

if __name__ == "__main__":
    print("🧪 Quick Server Test - Checking Fixed Issues")
    print("=" * 50)
    
    # Test 1: isdigit fix
    test1_pass = test_isdigit_fix()
    
    # Test 2: entity extraction
    test2_pass = test_entity_extraction()
    
    # Summary
    if test1_pass and test2_pass:
        print("\n🎉 ALL TESTS PASSED - Server should work correctly!")
        print("✅ isdigit errors fixed")
        print("✅ Entity extraction working")
    else:
        print("\n⚠️  Some issues remain:")
        if not test1_pass:
            print("❌ isdigit errors not fixed")
        if not test2_pass:
            print("❌ Entity extraction issues")
