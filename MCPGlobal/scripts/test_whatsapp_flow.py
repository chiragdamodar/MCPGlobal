#!/usr/bin/env python3
"""
WhatsApp Order Flow Test Script
Tests the complete pipeline: Parse → Map → Order → PO (if needed)
"""

import requests
import json
import sys

BASE_URL = "http://localhost:8000"

def test_case(name, payload, expected_status=None):
    """Run a test case"""
    print(f"\n{'='*50}")
    print(f"🧪 TEST: {name}")
    print(f"{'='*50}")
    
    try:
        response = requests.post(f"{BASE_URL}/api/wa/test", json=payload)
        result = response.json()
        
        print(f"📨 Request: {json.dumps(payload, indent=2)}")
        print(f"📨 Response: {json.dumps(result, indent=2)}")
        
        if expected_status and result.get("status") != expected_status:
            print(f"❌ Expected status '{expected_status}', got '{result.get('status')}'")
            return False
        else:
            print(f"✅ Test passed - Status: {result.get('status')}")
            return True
            
    except Exception as e:
        print(f"❌ Test failed with error: {e}")
        return False

def test_individual_endpoints():
    """Test individual endpoints"""
    print(f"\n{'='*50}")
    print(f"🔍 TESTING INDIVIDUAL ENDPOINTS")
    print(f"{'='*50}")
    
    # Test parsing endpoint
    parse_payload = {"message": "5kg tomatoes, 2 paneer, deliver at 8pm"}
    try:
        response = requests.post(f"{BASE_URL}/api/wa/parse", json=parse_payload)
        result = response.json()
        print(f"🧠 Parse Result: {json.dumps(result, indent=2)}")
    except Exception as e:
        print(f"❌ Parse endpoint failed: {e}")
        
    # Test webhook verification
    try:
        response = requests.get(f"{BASE_URL}/api/wa/webhook?hub.mode=subscribe&hub.verify_token=your_verify_token&hub.challenge=12345")
        print(f"🔐 Webhook verification: {response.text}")
    except Exception as e:
        print(f"❌ Webhook verification failed: {e}")

def main():
    print("🍕 RestaurantSync WhatsApp Flow Tests")
    print("=" * 50)
    
    # Test cases covering all scenarios
    test_cases = [
        {
            "name": "Happy Path - Full Order with Delivery",
            "payload": {
                "message": "5kg tomatoes, 2 paneer, deliver at 8pm",
                "from": "+919988776655"
            },
            "expected_status": "success"
        },
        {
            "name": "Low Stock Trigger - Should Create PO", 
            "payload": {
                "message": "10kg tomatoes, 5kg garlic",
                "from": "+919988776656" 
            },
            "expected_status": "success"
        },
        {
            "name": "Ambiguous Item - Cheese",
            "payload": {
                "message": "2kg cheese please",
                "from": "+919988776657"
            },
            "expected_status": "success"  # Should resolve to mozzarella via fuzzy match
        },
        {
            "name": "Fuzzy Matching - Tomatoesss",
            "payload": {
                "message": "3kg tomatoesss, 1 panner",
                "from": "+919988776658"
            },
            "expected_status": "success"
        },
        {
            "name": "Low Confidence - Nonsense",
            "payload": {
                "message": "blah blah random text",
                "from": "+919988776659"
            },
            "expected_status": "low_confidence"
        },
        {
            "name": "Pickup Order",
            "payload": {
                "message": "2kg paneer pickup tomorrow 2pm",
                "from": "+919988776660"
            },
            "expected_status": "success"
        },
        {
            "name": "Question Intent",
            "payload": {
                "message": "what items do you have?",
                "from": "+919988776661"
            },
            "expected_status": "low_confidence"  # Since our mock parser doesn't handle questions well
        }
    ]
    
    # Run all test cases
    passed = 0
    total = len(test_cases)
    
    for test_case_data in test_cases:
        if test_case(test_case_data["name"], test_case_data["payload"], test_case_data.get("expected_status")):
            passed += 1
            
    # Test individual endpoints
    test_individual_endpoints()
    
    # Summary
    print(f"\n{'='*50}")
    print(f"📊 TEST SUMMARY")
    print(f"{'='*50}")
    print(f"✅ Passed: {passed}/{total}")
    print(f"❌ Failed: {total - passed}/{total}")
    
    if passed == total:
        print("🎉 All tests passed!")
        sys.exit(0)
    else:
        print("⚠️  Some tests failed")
        sys.exit(1)

if __name__ == "__main__":
    main()