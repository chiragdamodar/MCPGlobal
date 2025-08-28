#!/usr/bin/env python3
"""
RestaurantSync Demo Script
This script demonstrates the secure multi-agent AI system for restaurant operations.
"""

import asyncio
import json
from datetime import datetime
from agents.whatsapp_agent import WhatsAppOrderAgent
from agents.inventory_agent import InventoryAgent

async def demo_whatsapp_order():
    """Demo: Process a WhatsApp order through the secure agent system"""
    print("🍕 RestaurantSync Demo: WhatsApp Order Processing")
    print("=" * 50)
    
    # Initialize agents
    whatsapp_agent = WhatsAppOrderAgent()
    inventory_agent = InventoryAgent()
    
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
    
    inventory_agent = InventoryAgent()
    
    print("🔍 Checking current stock levels...")
    result = await inventory_agent.check_stock_levels()
    
    print("\n📊 Inventory Status:")
    print(json.dumps(result, indent=2))
    
    return result

async def demo_secure_communication():
    """Demo: Show secure agent-to-agent communication"""
    print("\n🔒 RestaurantSync Demo: Secure Agent Communication")
    print("=" * 50)
    
    whatsapp_agent = WhatsAppOrderAgent()
    inventory_agent = InventoryAgent()
    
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

async def main():
    """Run all demos"""
    print("🚀 Starting RestaurantSync Demo")
    print("=" * 60)
    print(f"⏰ Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()
    
    try:
        # Run demos
        await demo_whatsapp_order()
        await demo_inventory_check()
        await demo_secure_communication()
        
        print("\n" + "=" * 60)
        print("✅ All demos completed successfully!")
        print("🎯 RestaurantSync is ready for deployment!")
        
    except Exception as e:
        print(f"\n❌ Demo failed: {e}")
        print("💡 Make sure you have set up your environment variables:")
        print("   - ANTHROPIC_API_KEY")
        print("   - DESCOPE_PROJECT_ID (optional for demo)")

if __name__ == "__main__":
    asyncio.run(main())
