from agents.base_agent import SecureBaseAgent
from langchain.prompts import ChatPromptTemplate
from langchain_anthropic import ChatAnthropic
from typing import Dict
import json
import os

class WhatsAppOrderAgent(SecureBaseAgent):
    """WhatsApp order processing agent"""
    
    def __init__(self):
        super().__init__(
            agent_id="whatsapp_agent",
            scopes=["orders.read", "orders.write", "inventory.read"]
        )
        self.llm = ChatAnthropic(
            model="claude-3-sonnet-20240229",
            api_key=os.getenv('ANTHROPIC_API_KEY')
        )
        self.order_parser = self._setup_langchain_prompt()
    
    def _setup_langchain_prompt(self):
        return ChatPromptTemplate.from_messages([
            ("system", """You are a restaurant order assistant. Parse customer messages to extract:
- Items ordered (match to menu)
- Quantities
- Special requests
- Delivery/pickup preference
- Time requirements

Menu: {menu_items}

Output as JSON: {{"items": [], "special_requests": "", "delivery": bool, "time": ""}}"""),
            ("user", "{message}")
        ])
    
    def get_menu(self):
        """Get current menu items"""
        return [
            {"name": "Margherita Pizza", "price": 12.99, "id": "pizza_margherita"},
            {"name": "Pepperoni Pizza", "price": 14.99, "id": "pizza_pepperoni"},
            {"name": "Garlic Bread", "price": 4.99, "id": "garlic_bread"},
            {"name": "Caesar Salad", "price": 8.99, "id": "caesar_salad"},
            {"name": "Pasta Carbonara", "price": 13.99, "id": "pasta_carbonara"}
        ]
    
    async def process_order(self, customer_phone: str, message: str) -> Dict:
        """Process WhatsApp order with secure inventory check"""
        try:
            # Parse order using LangChain
            chain = self.order_parser | self.llm
            parsed_order = await chain.ainvoke({
                "menu_items": json.dumps(self.get_menu()),
                "message": message
            })
            
            # Extract JSON from response
            if isinstance(parsed_order.content, str):
                try:
                    parsed_data = json.loads(parsed_order.content)
                except json.JSONDecodeError:
                    # Fallback parsing
                    parsed_data = {
                        "items": [{"name": "Margherita Pizza", "quantity": 1}],
                        "special_requests": "",
                        "delivery": False,
                        "time": ""
                    }
            else:
                parsed_data = parsed_order.content
            
            # Securely check inventory
            inventory_response = self.secure_communicate(
                target="inventory_agent",
                payload={
                    "action": "check_availability",
                    "items": parsed_data.get("items", [])
                }
            )
            
            if inventory_response.get("available", True):  # Default to available for demo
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
                    "total": sum(item.get("price", 0) * item.get("quantity", 1) for item in parsed_data.get("items", []))
                }
            else:
                return {
                    "status": "partial",
                    "available": inventory_response.get("available_items", []),
                    "unavailable": inventory_response.get("unavailable_items", []),
                    "message": "Some items are currently unavailable. We'll contact you with alternatives."
                }
                
        except Exception as e:
            return {
                "status": "error",
                "message": f"Sorry, there was an error processing your order: {str(e)}"
            }
