#!/usr/bin/env python3
"""
Test API endpoint directly to debug HTTP 422 error
"""
import requests
import json
import traceback

def test_query_endpoint():
    """Test the /query-kg endpoint with various payloads"""
    
    base_url = "http://localhost:5001"
    endpoint = f"{base_url}/query-kg"
    
    # Test payloads - both field names
    test_payloads = [
        {"question": "IPM Jakarta 2020"},
        {"query": "IPM Jakarta 2020"},  # Wrong field name
        {"question": "IPM Jakarta 2020", "max_results": 10, "include_reasoning": True}
    ]
    
    print("🔍 Testing /query-kg endpoint...")
    print(f"Target: {endpoint}")
    print()
    
    for i, payload in enumerate(test_payloads, 1):
        print(f"Test {i}: {payload}")
        try:
            response = requests.post(
                endpoint, 
                json=payload,
                headers={"Content-Type": "application/json"},
                timeout=10
            )
            
            print(f"  Status: {response.status_code}")
            
            if response.status_code == 200:
                try:
                    data = response.json()
                    print(f"  ✅ Success: {data.get('answer', '')[:100]}...")
                except:
                    print(f"  ✅ Success: {response.text[:100]}...")
            else:
                print(f"  ❌ Error: {response.text[:200]}")
                
        except requests.exceptions.ConnectionError:
            print(f"  ❌ Connection Error: Server not running on {base_url}")
        except Exception as e:
            print(f"  ❌ Exception: {e}")
        print()

def test_health_endpoint():
    """Test the /health endpoint"""
    try:
        response = requests.get("http://localhost:5001/health", timeout=5)
        print(f"Health check: {response.status_code}")
        if response.status_code == 200:
            data = response.json()
            print(f"  Status: {data.get('status')}")
            print(f"  Data count: {data.get('data_count')}")
        return True
    except Exception as e:
        print(f"Health check failed: {e}")
        return False

if __name__ == "__main__":
    print("🧪 API ENDPOINT TEST")
    print("=" * 50)
    
    # Test health first
    if test_health_endpoint():
        print("\n" + "=" * 50)
        test_query_endpoint()
    else:
        print("❌ Server not responding. Please start server first:")
        print("   python kg_rag/working_server.py")
