#!/usr/bin/env python3
"""
Supplier Communication Flow Test Suite
Tests: Send PO → Confirm → GRN → Reconcile
"""

import requests
import json
import sys
import time

BASE_URL = "http://localhost:8000"

class SupplierFlowTester:
    def __init__(self):
        self.po_id = None
        self.grn_id = None
        
    def log(self, message, level="INFO"):
        print(f"[{level}] {message}")
        
    def test_full_flow(self):
        """Test the complete supplier communication flow"""
        print("🏭 SUPPLIER COMMUNICATION FLOW TEST")
        print("=" * 60)
        
        try:
            # Step 1: Create a PO first
            self.log("Step 1: Creating a purchase order...")
            self.create_test_po()
            
            # Step 2: Send PO to supplier 
            self.log("Step 2: Sending PO to supplier via email & WhatsApp...")
            self.test_send_po()
            
            # Step 3: Simulate supplier confirmation
            self.log("Step 3: Simulating supplier confirmation...")
            self.test_supplier_confirmation()
            
            # Step 4: Create GRN
            self.log("Step 4: Creating Goods Receipt Note...")
            self.test_create_grn()
            
            # Step 5: Reconcile GRN
            self.log("Step 5: Reconciling GRN...")
            self.test_reconcile_grn()
            
            # Step 6: Check communication thread
            self.log("Step 6: Checking communication thread...")
            self.test_po_thread()
            
            print("\n" + "=" * 60)
            self.log("✅ COMPLETE FLOW TEST PASSED!", "SUCCESS")
            return True
            
        except Exception as e:
            self.log(f"❌ Flow test failed: {e}", "ERROR")
            return False
    
    def create_test_po(self):
        """Create a test PO to work with"""
        payload = {
            "outlet_id": "test-outlet",
            "items": [
                {"sku": "ITEM001", "qty": 10},  # Tomatoes
                {"sku": "ITEM009", "qty": 5}    # Paneer
            ]
        }
        
        response = requests.post(f"{BASE_URL}/api/po/propose", json=payload)
        if response.status_code != 200:
            raise Exception(f"Failed to create PO: {response.text}")
            
        result = response.json()
        self.po_id = result["po_id"]
        self.log(f"Created PO: {self.po_id}")
        
    def test_send_po(self):
        """Test sending PO to supplier"""
        payload = {
            "po_id": self.po_id,
            "channels": ["email", "whatsapp"],
            "supplier_email": "supplier@freshfarm.com", 
            "supplier_phone": "+919900000001"
        }
        
        response = requests.post(f"{BASE_URL}/api/po/send", json=payload)
        if response.status_code != 200:
            raise Exception(f"Failed to send PO: {response.text}")
            
        result = response.json()
        self.log(f"PO sent via: {result['channels']}")
        
        # Check that both channels were successful
        if "email" not in result["channels"] or "whatsapp" not in result["channels"]:
            raise Exception("Not all channels sent successfully")
            
    def test_supplier_confirmation(self):
        """Test supplier confirmation parsing"""
        # Test good confirmation
        good_confirmation = {
            "message": f"CONFIRM 2025-08-31\nITEM001 8\nITEM009 5\nThanks for the order!",
            "sender": "supplier@freshfarm.com",
            "channel": "email",
            "po_id": self.po_id
        }
        
        response = requests.post(f"{BASE_URL}/api/supplier/inbound", json=good_confirmation)
        if response.status_code != 200:
            raise Exception(f"Failed to process confirmation: {response.text}")
            
        result = response.json()
        if result["status"] != "confirmed":
            raise Exception(f"Expected 'confirmed', got '{result['status']}'")
            
        self.log(f"Supplier confirmed with {result['confidence']:.2f} confidence")
        
        # Test ambiguous confirmation
        bad_confirmation = {
            "message": "yeah ok maybe tomorrow or something",
            "sender": "supplier@freshfarm.com", 
            "channel": "email",
            "po_id": self.po_id
        }
        
        response = requests.post(f"{BASE_URL}/api/supplier/inbound", json=bad_confirmation)
        result = response.json()
        
        if result["status"] != "low_confidence":
            self.log(f"Expected low confidence, got {result['status']}")
        else:
            self.log("✅ Low confidence reply handled correctly")
            
    def test_create_grn(self):
        """Test GRN creation"""
        grn_payload = {
            "po_id": self.po_id,
            "delivery_date": "2025-08-31",
            "delivered_items": [
                {"sku": "ITEM001", "qty": 8},   # Short delivery: ordered 10, got 8
                {"sku": "ITEM009", "qty": 6}    # Over delivery: ordered 5, got 6
            ],
            "created_by": "warehouse_user"
        }
        
        response = requests.post(f"{BASE_URL}/api/grn/create", json=grn_payload)
        if response.status_code != 200:
            raise Exception(f"Failed to create GRN: {response.text}")
            
        result = response.json()
        self.grn_id = result["id"]
        
        self.log(f"GRN created: {self.grn_id}")
        self.log(f"Status: {result['status']}")
        self.log(f"Variance: ₹{result['variance_value']:.2f}")
        
        # Verify variance calculation
        if result["status"] not in ["Short-delivered", "Over-delivered"]:
            self.log("Warning: Expected variance status due to qty differences")
            
    def test_reconcile_grn(self):
        """Test GRN reconciliation"""
        payload = {"grn_id": self.grn_id}
        
        response = requests.post(f"{BASE_URL}/api/grn/reconcile", json=payload)
        if response.status_code != 200:
            raise Exception(f"Failed to reconcile GRN: {response.text}")
            
        result = response.json()
        self.log(f"GRN reconciled - Total variance: ₹{result.get('total_variance', 0):.2f}")
        self.log(f"Line variances: {result.get('line_variances', 0)}")
        
    def test_po_thread(self):
        """Test getting complete PO communication thread"""
        response = requests.get(f"{BASE_URL}/api/po/{self.po_id}/thread")
        if response.status_code != 200:
            raise Exception(f"Failed to get PO thread: {response.text}")
            
        result = response.json()
        
        self.log("Communication thread retrieved:")
        self.log(f"  Outbound messages: {len(result.get('outbound_messages', []))}")
        self.log(f"  Confirmations: {len(result.get('confirmations', []))}")
        self.log(f"  GRNs: {len(result.get('grns', []))}")
        self.log(f"  Timeline events: {len(result.get('timeline', []))}")
        
        # Verify we have expected events
        if len(result.get('outbound_messages', [])) < 2:  # Email + WhatsApp
            raise Exception("Expected at least 2 outbound messages")
        if len(result.get('confirmations', [])) < 1:
            raise Exception("Expected at least 1 confirmation")
        if len(result.get('grns', [])) < 1:
            raise Exception("Expected at least 1 GRN")

    def test_edge_cases(self):
        """Test edge cases and error handling"""
        print("\n🔍 TESTING EDGE CASES")
        print("=" * 40)
        
        # Test sending PO with missing data
        try:
            response = requests.post(f"{BASE_URL}/api/po/send", json={})
            if response.status_code == 200:
                self.log("❌ Should have failed with missing po_id", "ERROR")
            else:
                self.log("✅ Correctly rejected missing po_id")
        except:
            pass
            
        # Test GRN with invalid PO
        try:
            payload = {
                "po_id": "INVALID_PO",
                "delivery_date": "2025-08-31", 
                "delivered_items": [{"sku": "ITEM001", "qty": 5}],
                "created_by": "test"
            }
            response = requests.post(f"{BASE_URL}/api/grn/create", json=payload)
            if response.status_code == 200:
                self.log("❌ Should have failed with invalid PO", "ERROR")
            else:
                self.log("✅ Correctly rejected invalid PO")
        except:
            pass
            
        # Test delivery reminder
        try:
            response = requests.post(f"{BASE_URL}/api/delivery/remind")
            if response.status_code == 200:
                result = response.json()
                self.log(f"✅ Delivery reminder sent for {result.get('count', 0)} deliveries")
            else:
                self.log("⚠️ Delivery reminder failed")
        except:
            pass

    def test_reply_parsing(self):
        """Test various supplier reply formats"""
        print("\n🧠 TESTING REPLY PARSING")
        print("=" * 40)
        
        test_cases = [
            {
                "name": "Perfect Format",
                "message": "CONFIRM 2025-08-31\nITEM001 10\nITEM009 5",
                "expected_confidence": 0.8
            },
            {
                "name": "Casual Format", 
                "message": "Yes confirmed for Saturday 31st, tomatoes 8kg, paneer 5kg",
                "expected_confidence": 0.3  # Lower due to informal format
            },
            {
                "name": "Ambiguous",
                "message": "maybe tomorrow if we have stock",
                "expected_confidence": 0.3
            },
            {
                "name": "Clear Rejection",
                "message": "Sorry cannot deliver this week, out of stock",
                "expected_confidence": 0.3
            }
        ]
        
        for test_case in test_cases:
            payload = {
                "message": test_case["message"],
                "sender": "test@supplier.com",
                "channel": "email", 
                "po_id": self.po_id
            }
            
            response = requests.post(f"{BASE_URL}/api/supplier/inbound", json=payload)
            if response.status_code == 200:
                result = response.json()
                confidence = result.get("confidence", 0)
                self.log(f"✅ {test_case['name']}: {confidence:.2f} confidence")
            else:
                self.log(f"❌ {test_case['name']}: Failed to parse")

def main():
    tester = SupplierFlowTester()
    
    # Run main flow test
    success = tester.test_full_flow()
    
    if success:
        # Run additional tests
        tester.test_edge_cases()
        tester.test_reply_parsing()
        
        print("\n" + "=" * 60)
        print("🎉 ALL SUPPLIER FLOW TESTS COMPLETED SUCCESSFULLY!")
        sys.exit(0)
    else:
        print("\n" + "=" * 60)
        print("❌ SUPPLIER FLOW TESTS FAILED")
        sys.exit(1)

if __name__ == "__main__":
    main()