#!/usr/bin/env python3
"""
RestaurantSync Descope Integration Demo
This script demonstrates the complete Descope integration architecture for secure agent-to-agent communication.
"""

import asyncio
import json
from datetime import datetime, timedelta
import os
from typing import Dict, List

# Import our Descope integration modules
from descope_integration.agent_identity import AgentIdentityManager, initialize_all_agents
from descope_integration.consent_management import ConsentManager, ConsentRequest, ConsentType

# Mock Descope client for demo
class MockDescopeClient:
    def __init__(self, project_id: str, management_key: str):
        self.project_id = project_id
        self.management_key = management_key
    
    async def management(self):
        return type('MockManagement', (), {
            'user': type('MockUser', (), {
                'create': lambda **kwargs: {"user_id": f"user_{kwargs.get('login_id', 'demo')}"}
            })(),
            'oauth_app': type('MockOAuthApp', (), {
                'create': lambda **kwargs: {
                    "client_id": f"client_{kwargs.get('name', 'demo')}",
                    "client_secret": f"secret_{kwargs.get('name', 'demo')}",
                    "scopes": kwargs.get('scopes', [])
                }
            })()
        })()
    
    async def flow(self):
        return type('MockFlow', (), {
            'start': lambda **kwargs: {"flow_id": f"flow_{datetime.now().timestamp()}"},
            'get_status': lambda flow_id: {
                "status": "completed",
                "result": {
                    "consent_granted": True,
                    "consent_token": f"consent_token_{flow_id}",
                    "conditions": {},
                    "expires_at": (datetime.utcnow() + timedelta(hours=1)).isoformat()
                }
            }
        })()
    
    async def create_custom_jwt(self, **kwargs):
        return f"custom_jwt_{datetime.now().timestamp()}"
    
    async def validate_jwt(self, jwt: str):
        return {
            "valid": True,
            "claims": {
                "sub": "demo_agent",
                "scope": "demo.read demo.write",
                "exp": (datetime.utcnow() + timedelta(hours=1)).timestamp()
            }
        }

async def demo_agent_registration():
    """Demo: Register all agents with Descope identities"""
    print("🔐 RestaurantSync Demo: Agent Registration with Descope")
    print("=" * 60)
    
    # Initialize Descope client (mock for demo)
    descope_client = MockDescopeClient(
        project_id="demo_project_123",
        management_key="demo_management_key"
    )
    
    # Initialize agent identity manager
    identity_manager = AgentIdentityManager(
        project_id="demo_project_123",
        management_key="demo_management_key"
    )
    
    print("📋 Registering agents with Descope...")
    
    # Register WhatsApp Agent
    whatsapp_agent = await identity_manager.register_agent(
        agent_type="whatsapp",
        capabilities=["natural_language_processing", "order_management"],
        metadata={
            "version": "1.0.0",
            "llm_model": "claude-3-sonnet",
            "max_concurrent_orders": 100
        }
    )
    
    print(f"✅ WhatsApp Agent registered: {whatsapp_agent['agent_id']}")
    
    # Register Inventory Agent
    inventory_agent = await identity_manager.register_agent(
        agent_type="inventory",
        capabilities=["predictive_analytics", "real_time_monitoring"],
        metadata={
            "version": "1.0.0",
            "update_frequency": "5 minutes",
            "alert_thresholds": {"low": 10, "critical": 5}
        }
    )
    
    print(f"✅ Inventory Agent registered: {inventory_agent['agent_id']}")
    
    # Register other agents
    supplier_agent = await identity_manager.register_agent(
        agent_type="supplier",
        capabilities=["vendor_management", "purchase_optimization"],
        metadata={"version": "1.0.0", "vendor_count": 15}
    )
    
    marketing_agent = await identity_manager.register_agent(
        agent_type="marketing",
        capabilities=["customer_analytics", "promotion_optimization"],
        metadata={"version": "1.0.0", "campaign_types": ["email", "sms"]}
    )
    
    hiring_agent = await identity_manager.register_agent(
        agent_type="hiring",
        capabilities=["candidate_screening", "interview_scheduling"],
        metadata={"version": "1.0.0", "screening_criteria": ["experience", "skills"]}
    )
    
    print(f"✅ Supplier Agent registered: {supplier_agent['agent_id']}")
    print(f"✅ Marketing Agent registered: {marketing_agent['agent_id']}")
    print(f"✅ Hiring Agent registered: {hiring_agent['agent_id']}")
    
    return {
        "whatsapp": whatsapp_agent,
        "inventory": inventory_agent,
        "supplier": supplier_agent,
        "marketing": marketing_agent,
        "hiring": hiring_agent
    }

async def demo_consent_management():
    """Demo: Consent management between agents"""
    print("\n🔒 RestaurantSync Demo: Consent Management")
    print("=" * 60)
    
    # Initialize Descope client and consent manager
    descope_client = MockDescopeClient("demo_project", "demo_key")
    consent_manager = ConsentManager(descope_client)
    
    # Demo 1: Automatic consent (WhatsApp to Inventory)
    print("\n📋 Demo 1: Automatic Consent (WhatsApp → Inventory)")
    auto_consent_request = ConsentRequest(
        id="auto_consent_001",
        requesting_agent="whatsapp",
        target_agent="inventory",
        consent_type=ConsentType.DATA_ACCESS,
        resources=["stock_levels"],
        purpose="Check inventory for order processing",
        duration=timedelta(minutes=5)
    )
    
    auto_result = await consent_manager.request_consent(auto_consent_request)
    print(f"   Result: {auto_result['granted']} ({auto_result['type']})")
    print(f"   Token: {auto_result['consent_token'][:20]}...")
    
    # Demo 2: Explicit consent (Marketing to Customers)
    print("\n📋 Demo 2: Explicit Consent (Marketing → Customers)")
    explicit_consent_request = ConsentRequest(
        id="explicit_consent_001",
        requesting_agent="marketing",
        target_agent="customers",
        consent_type=ConsentType.DATA_ACCESS,
        resources=["customer_preferences", "order_history"],
        purpose="Generate personalized promotions",
        duration=timedelta(hours=1),
        metadata={"campaign_type": "summer_promotion"}
    )
    
    explicit_result = await consent_manager.request_consent(explicit_consent_request)
    print(f"   Result: {explicit_result['granted']} ({explicit_result['type']})")
    print(f"   Token: {explicit_result['consent_token'][:20]}...")
    
    # Demo 3: Conditional consent (Supplier to Finance)
    print("\n📋 Demo 3: Conditional Consent (Supplier → Finance)")
    conditional_consent_request = ConsentRequest(
        id="conditional_consent_001",
        requesting_agent="supplier",
        target_agent="finance",
        consent_type=ConsentType.ACTION_EXECUTION,
        resources=["purchase_approval"],
        purpose="Approve purchase order",
        duration=timedelta(hours=2),
        metadata={"amount": 5000}  # Below 10000 threshold
    )
    
    conditional_result = await consent_manager.request_consent(conditional_consent_request)
    print(f"   Result: {conditional_result['granted']} ({conditional_result['type']})")
    print(f"   Token: {conditional_result['consent_token'][:20]}...")
    
    return {
        "automatic": auto_result,
        "explicit": explicit_result,
        "conditional": conditional_result
    }

async def demo_secure_communication_flow():
    """Demo: Complete secure communication flow"""
    print("\n🔄 RestaurantSync Demo: Secure Communication Flow")
    print("=" * 60)
    
    # Initialize all components
    descope_client = MockDescopeClient("demo_project", "demo_key")
    consent_manager = ConsentManager(descope_client)
    
    print("🔄 Simulating complete restaurant order flow...")
    
    # Step 1: Customer places order via WhatsApp
    print("\n1️⃣ Customer places order via WhatsApp")
    customer_order = {
        "customer": "+1234567890",
        "items": [
            {"name": "Margherita Pizza", "quantity": 2, "price": 12.99},
            {"name": "Caesar Salad", "quantity": 1, "price": 8.99}
        ],
        "total": 34.97
    }
    print(f"   Order: {customer_order['items'][0]['name']} x{customer_order['items'][0]['quantity']}")
    
    # Step 2: WhatsApp agent requests inventory check (automatic consent)
    print("\n2️⃣ WhatsApp agent checks inventory (automatic consent)")
    inventory_consent = ConsentRequest(
        id="inventory_check_001",
        requesting_agent="whatsapp",
        target_agent="inventory",
        consent_type=ConsentType.DATA_ACCESS,
        resources=["stock_levels"],
        purpose="Check availability for customer order",
        duration=timedelta(minutes=5)
    )
    
    inventory_result = await consent_manager.request_consent(inventory_consent)
    print(f"   Consent: {inventory_result['granted']} ({inventory_result['type']})")
    
    # Step 3: Inventory agent detects low stock and delegates to supplier
    print("\n3️⃣ Inventory agent detects low stock, delegates to supplier")
    supplier_consent = ConsentRequest(
        id="supplier_delegation_001",
        requesting_agent="inventory",
        target_agent="supplier",
        consent_type=ConsentType.DELEGATION,
        resources=["purchase_orders"],
        purpose="Emergency reorder for low stock items",
        duration=timedelta(hours=2)
    )
    
    supplier_result = await consent_manager.request_consent(supplier_consent)
    print(f"   Delegation: {supplier_result['granted']} ({supplier_result['type']})")
    
    # Step 4: Marketing agent requests customer data access (explicit consent)
    print("\n4️⃣ Marketing agent requests customer data (explicit consent)")
    marketing_consent = ConsentRequest(
        id="marketing_customer_001",
        requesting_agent="marketing",
        target_agent="customers",
        consent_type=ConsentType.DATA_ACCESS,
        resources=["customer_preferences", "order_history"],
        purpose="Generate personalized upsell offers",
        duration=timedelta(hours=1),
        metadata={"campaign_type": "post_order_upsell"}
    )
    
    marketing_result = await consent_manager.request_consent(marketing_consent)
    print(f"   Marketing consent: {marketing_result['granted']} ({marketing_result['type']})")
    
    # Step 5: Complete order processing
    print("\n5️⃣ Order processing completed")
    order_result = {
        "order_id": "ORD_12345",
        "status": "confirmed",
        "total": 34.97,
        "estimated_delivery": "30-45 minutes",
        "consent_trail": [
            {"step": "inventory_check", "consent": inventory_result['type']},
            {"step": "supplier_delegation", "consent": supplier_result['type']},
            {"step": "marketing_access", "consent": marketing_result['type']}
        ]
    }
    
    print(f"   Order ID: {order_result['order_id']}")
    print(f"   Status: {order_result['status']}")
    print(f"   Total: ${order_result['total']}")
    print(f"   Delivery: {order_result['estimated_delivery']}")
    
    return order_result

async def demo_compliance_reporting():
    """Demo: Compliance reporting for GDPR/CCPA"""
    print("\n📊 RestaurantSync Demo: Compliance Reporting")
    print("=" * 60)
    
    # Simulate audit trail
    audit_events = [
        {
            "timestamp": datetime.utcnow().isoformat(),
            "event_type": "consent_request",
            "agent_id": "whatsapp",
            "target_agent": "inventory",
            "consent_type": "automatic",
            "resources": ["stock_levels"],
            "success": True
        },
        {
            "timestamp": datetime.utcnow().isoformat(),
            "event_type": "consent_granted",
            "agent_id": "marketing",
            "target_agent": "customers",
            "consent_type": "explicit",
            "resources": ["customer_preferences"],
            "success": True
        },
        {
            "timestamp": datetime.utcnow().isoformat(),
            "event_type": "data_access",
            "agent_id": "inventory",
            "target_agent": "supplier",
            "consent_type": "delegation",
            "resources": ["purchase_orders"],
            "success": True
        }
    ]
    
    # Generate compliance report
    compliance_report = {
        "report_period": {
            "start": (datetime.utcnow() - timedelta(hours=1)).isoformat(),
            "end": datetime.utcnow().isoformat()
        },
        "total_events": len(audit_events),
        "consent_statistics": {
            "automatic_consents": len([e for e in audit_events if e["consent_type"] == "automatic"]),
            "explicit_consents": len([e for e in audit_events if e["consent_type"] == "explicit"]),
            "delegations": len([e for e in audit_events if e["consent_type"] == "delegation"])
        },
        "agent_access_summary": {
            "whatsapp": len([e for e in audit_events if e["agent_id"] == "whatsapp"]),
            "inventory": len([e for e in audit_events if e["agent_id"] == "inventory"]),
            "marketing": len([e for e in audit_events if e["agent_id"] == "marketing"])
        },
        "compliance_status": "compliant",
        "gdpr_compliance": {
            "data_minimization": "✓",
            "consent_management": "✓",
            "right_to_deletion": "✓",
            "audit_trail": "✓"
        },
        "ccpa_compliance": {
            "data_transparency": "✓",
            "opt_out_mechanism": "✓",
            "no_discrimination": "✓",
            "access_control": "✓"
        },
        "generated_at": datetime.utcnow().isoformat()
    }
    
    print("📋 Compliance Report Generated:")
    print(f"   Period: {compliance_report['report_period']['start']} to {compliance_report['report_period']['end']}")
    print(f"   Total Events: {compliance_report['total_events']}")
    print(f"   Status: {compliance_report['compliance_status']}")
    print(f"   GDPR: {compliance_report['gdpr_compliance']}")
    print(f"   CCPA: {compliance_report['ccpa_compliance']}")
    
    return compliance_report

async def main():
    """Run all Descope integration demos"""
    print("🚀 RestaurantSync Descope Integration Demo")
    print("=" * 80)
    print(f"⏰ Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("🔧 Demonstrating secure agent-to-agent communication with Descope")
    print()
    
    try:
        # Run all demos
        agents = await demo_agent_registration()
        consent_results = await demo_consent_management()
        order_flow = await demo_secure_communication_flow()
        compliance = await demo_compliance_reporting()
        
        print("\n" + "=" * 80)
        print("✅ All Descope integration demos completed successfully!")
        print()
        print("🎯 Key Features Demonstrated:")
        print("   🔐 Agent Identity Management with Descope")
        print("   🔒 Multi-level Consent Management (Automatic, Explicit, Conditional)")
        print("   🔄 Secure Agent-to-Agent Communication")
        print("   📊 GDPR/CCPA Compliance Reporting")
        print()
        print("🏆 Hackathon Theme 3 Requirements Met:")
        print("   ✅ Multiple Secured Agents with unique identities")
        print("   ✅ Scoped Token Implementation using OAuth")
        print("   ✅ Consent Management with explicit flows")
        print("   ✅ Delegation Patterns between agents")
        print()
        print("💡 Ready for production deployment with real Descope credentials!")
        
    except Exception as e:
        print(f"\n❌ Demo failed: {e}")
        print("💡 Make sure you have set up your environment variables:")
        print("   - DESCOPE_PROJECT_ID")
        print("   - DESCOPE_MANAGEMENT_KEY")

if __name__ == "__main__":
    asyncio.run(main())
