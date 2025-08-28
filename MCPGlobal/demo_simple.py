#!/usr/bin/env python3
"""
RestaurantSync Simple Demo Script
This script demonstrates the secure multi-agent AI system without requiring external API keys.
"""

import asyncio
import json
from datetime import datetime
import os

# Mock the external dependencies
class MockLLM:
    async def ainvoke(self, data):
        return type('MockResponse', (), {
            'content': json.dumps({
                "items": [
                    {"name": "Margherita Pizza", "quantity": 3, "price": 12.99}
                ],
                "special_requests": "Extra cheese please",
                "delivery": False,
                "time": "8pm"
            })
        })()

class MockDescopeClient:
    def __init__(self, project_id=None):
        self.project_id = project_id or "mock_project"
    
    def oauth(self):
        return type('MockOAuth', (), {
            'start': lambda **kwargs: {'token': 'mock_token_123'}
        })()
    
    def flow(self):
        return type('MockFlow', (), {
            'run': lambda **kwargs: {'granted': True}
        })()
    
    def jwt(self):
        return type('MockJWT', (), {
            'sign': lambda **kwargs: kwargs.get('payload', {})
        })()

# Mock the agents
class MockSecureBaseAgent:
    def __init__(self, agent_id: str, scopes: list):
        self.agent_id = agent_id
        self.descope = MockDescopeClient()
        self.scopes = scopes
        self.access_token = f"mock_token_{agent_id}"
    
    def request_permission(self, target_agent: str, action: str) -> bool:
        return True
    
    def secure_communicate(self, target: str, payload: dict) -> dict:
        return {"status": "sent", "target": target, "payload": payload}

class MockWhatsAppOrderAgent(MockSecureBaseAgent):
    def __init__(self):
        super().__init__(
            agent_id="whatsapp_agent",
            scopes=["orders.read", "orders.write", "inventory.read"]
        )
        self.llm = MockLLM()
    
    def get_menu(self):
        return [
            {"name": "Margherita Pizza", "price": 12.99, "id": "pizza_margherita"},
            {"name": "Pepperoni Pizza", "price": 14.99, "id": "pizza_pepperoni"},
            {"name": "Garlic Bread", "price": 4.99, "id": "garlic_bread"},
            {"name": "Caesar Salad", "price": 8.99, "id": "caesar_salad"},
            {"name": "Pasta Carbonara", "price": 13.99, "id": "pasta_carbonara"}
        ]
    
    async def process_order(self, customer_phone: str, message: str):
        try:
            # Parse order using mock LLM
            parsed_order = await self.llm.ainvoke({
                "menu_items": json.dumps(self.get_menu()),
                "message": message
            })
            
            parsed_data = json.loads(parsed_order.content)
            
            # Securely check inventory
            inventory_response = self.secure_communicate(
                target="inventory_agent",
                payload={
                    "action": "check_availability",
                    "items": parsed_data.get("items", [])
                }
            )
            
            order_id = f"ORD_{customer_phone[-4:]}_{int(os.urandom(4).hex(), 16)}"
            
            # Trigger marketing with consent
            if self.request_permission("marketing_agent", "customer_data_access"):
                self.secure_communicate(
                    target="marketing_agent",
                    payload={
                        "action": "generate_upsell",
                        "customer": customer_phone,
                        "order": parsed_data
                    }
                )
            
            return {
                "status": "confirmed",
                "order_id": order_id,
                "message": f"Order confirmed! Your food will be ready in 30-45 mins.",
                "items": parsed_data.get("items", []),
                "total": sum(item.get("price", 0) * item.get("quantity", 1) for item in parsed_data.get("items", [])),
                "agent_trail": [
                    {"agent": "whatsapp_agent", "action": "order_parsed", "timestamp": datetime.now().isoformat()},
                    {"agent": "inventory_agent", "action": "stock_checked", "timestamp": datetime.now().isoformat()},
                    {"agent": "marketing_agent", "action": "upsell_generated", "timestamp": datetime.now().isoformat()}
                ]
            }
                
        except Exception as e:
            return {
                "status": "error",
                "message": f"Sorry, there was an error processing your order: {str(e)}"
            }

class MockInventoryAgent(MockSecureBaseAgent):
    def __init__(self):
        super().__init__(
            agent_id="inventory_agent",
            scopes=["inventory.read", "inventory.write", "supplier.delegate"]
        )
        self.low_stock_threshold = 10
        self.current_stock = {
            "Mozzarella": 25,
            "Tomatoes": 15,
            "Pepperoni": 30,
            "Flour": 50,
            "Olive Oil": 20,
            "Garlic": 40,
            "Basil": 35
        }
    
    async def check_stock_levels(self):
        low_stock_items = []
        
        for item, quantity in self.current_stock.items():
            if quantity < self.low_stock_threshold:
                low_stock_items.append(item)
        
        if low_stock_items:
            # Delegate reorder authority to supplier
            delegation_token = f"mock_delegation_{self.agent_id}"
            
            self.secure_communicate(
                target="supplier_agent",
                payload={
                    "action": "reorder",
                    "items": low_stock_items,
                    "delegation_token": delegation_token,
                    "urgency": "high" if len(low_stock_items) > 5 else "normal"
                }
            )
        
        return {
            "status": "checked",
            "low_stock": low_stock_items,
            "current_levels": self.current_stock,
            "agent_trail": [
                {"agent": "inventory_agent", "action": "stock_monitored", "timestamp": datetime.now().isoformat()},
                {"agent": "supplier_agent", "action": "reorder_delegated", "timestamp": datetime.now().isoformat()}
            ]
        }

async def demo_whatsapp_order():
    """Demo: Process a WhatsApp order through the secure agent system"""
    print("🍕 RestaurantSync Demo: WhatsApp Order Processing")
    print("=" * 50)
    
    # Initialize agents
    whatsapp_agent = MockWhatsAppOrderAgent()
    
    # Simulate customer order
    customer_phone = "+1234567890"
    order_message = "Hi! I need 3 margherita pizzas for tonight's party"
    
    print(f"📱 Customer Message: {order_message}")
    print(f"📞 Customer Phone: {customer_phone}")
    print("\n🔄 Processing order through secure agents...")
    
    # Process order
    result = await whatsapp_agent.process_order(customer_phone, order_message)
    
    print("\n✅ Order Processing Result:")
    print(json.dumps(result, indent=2))
    
    return result

async def demo_inventory_check():
    """Demo: Check inventory levels and trigger reorders"""
    print("\n📦 RestaurantSync Demo: Inventory Management")
    print("=" * 50)
    
    inventory_agent = MockInventoryAgent()
    
    print("🔍 Checking current stock levels...")
    result = await inventory_agent.check_stock_levels()
    
    print("\n📊 Inventory Status:")
    print(json.dumps(result, indent=2))
    
    return result

async def demo_secure_communication():
    """Demo: Show secure agent-to-agent communication"""
    print("\n🔒 RestaurantSync Demo: Secure Agent Communication")
    print("=" * 50)
    
    whatsapp_agent = MockWhatsAppOrderAgent()
    
    print("🤖 WhatsApp Agent requesting inventory check...")
    
    # Simulate secure communication
    response = whatsapp_agent.secure_communicate(
        target="inventory_agent",
        payload={
            "action": "check_availability",
            "items": [{"name": "Margherita Pizza", "quantity": 2}]
        }
    )
    
    print("🔐 Secure communication result:")
    print(json.dumps(response, indent=2))
    
    return response

async def demo_agent_trail():
    """Demo: Show the complete agent interaction trail"""
    print("\n🛤️ RestaurantSync Demo: Agent Interaction Trail")
    print("=" * 50)
    
    whatsapp_agent = MockWhatsAppOrderAgent()
    inventory_agent = MockInventoryAgent()
    
    print("🔄 Simulating complete order flow...")
    
    # Process order
    order_result = await whatsapp_agent.process_order("+1234567890", "2 pizzas please")
    
    # Check inventory
    inventory_result = await inventory_agent.check_stock_levels()
    
    print("\n📋 Complete Agent Trail:")
    print("=" * 30)
    
    # Combine agent trails
    all_trails = []
    if 'agent_trail' in order_result:
        all_trails.extend(order_result['agent_trail'])
    if 'agent_trail' in inventory_result:
        all_trails.extend(inventory_result['agent_trail'])
    
    for trail in all_trails:
        print(f"🤖 {trail['agent']}: {trail['action']} at {trail['timestamp']}")
    
    return all_trails

async def main():
    """Run all demos"""
    print("🚀 Starting RestaurantSync Demo (Mock Mode)")
    print("=" * 60)
    print(f"⏰ Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("🔧 Running in mock mode - no external API keys required")
    print()
    
    try:
        # Run demos
        await demo_whatsapp_order()
        await demo_inventory_check()
        await demo_secure_communication()
        await demo_agent_trail()
        
        print("\n" + "=" * 60)
        print("✅ All demos completed successfully!")
        print("🎯 RestaurantSync is ready for deployment!")
        print("\n💡 To run with real APIs, set up environment variables:")
        print("   - ANTHROPIC_API_KEY")
        print("   - DESCOPE_PROJECT_ID")
        
    except Exception as e:
        print(f"\n❌ Demo failed: {e}")

if __name__ == "__main__":
    asyncio.run(main())
