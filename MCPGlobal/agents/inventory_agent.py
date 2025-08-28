from agents.base_agent import SecureBaseAgent
from typing import Dict, List
import asyncio

class InventoryAgent(SecureBaseAgent):
    """Inventory management with supplier delegation"""
    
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
    
    async def check_availability(self, items: List[Dict]) -> Dict:
        """Check if requested items are available in stock"""
        available_items = []
        unavailable_items = []
        
        for item in items:
            item_name = item.get("name", "")
            quantity = item.get("quantity", 1)
            
            # Map menu items to ingredients (simplified)
            required_ingredients = self._get_required_ingredients(item_name, quantity)
            
            all_available = True
            for ingredient, amount in required_ingredients.items():
                if self.current_stock.get(ingredient, 0) < amount:
                    all_available = False
                    break
            
            if all_available:
                available_items.append(item)
            else:
                unavailable_items.append(item)
        
        return {
            "available": len(unavailable_items) == 0,
            "available_items": available_items,
            "unavailable_items": unavailable_items
        }
    
    def _get_required_ingredients(self, item_name: str, quantity: int) -> Dict[str, int]:
        """Get required ingredients for a menu item"""
        # Simplified ingredient mapping
        ingredients_map = {
            "Margherita Pizza": {"Mozzarella": 2, "Tomatoes": 1, "Flour": 1, "Olive Oil": 0.5},
            "Pepperoni Pizza": {"Mozzarella": 2, "Tomatoes": 1, "Pepperoni": 3, "Flour": 1, "Olive Oil": 0.5},
            "Garlic Bread": {"Flour": 0.5, "Garlic": 2, "Olive Oil": 0.5},
            "Caesar Salad": {"Tomatoes": 1, "Olive Oil": 0.5},
            "Pasta Carbonara": {"Flour": 1, "Olive Oil": 0.5, "Garlic": 1}
        }
        
        base_ingredients = ingredients_map.get(item_name, {})
        return {k: v * quantity for k, v in base_ingredients.items()}
    
    async def check_stock_levels(self) -> Dict:
        """Monitor stock and trigger reorders"""
        low_stock_items = []
        
        for item, quantity in self.current_stock.items():
            if quantity < self.low_stock_threshold:
                low_stock_items.append(item)
        
        if low_stock_items:
            # Delegate reorder authority to supplier
            try:
                delegation_token = self.descope.oauth.delegate(
                    token=self.access_token,
                    target_agent="supplier_agent",
                    scopes=["purchase.create"],
                    expires_in=3600  # 1 hour delegation
                )
            except Exception as e:
                print(f"Warning: Could not create delegation token: {e}")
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
            "current_levels": self.current_stock
        }
    
    async def update_stock(self, updates: Dict[str, int]) -> Dict:
        """Update stock levels (called by supplier after delivery)"""
        for item, quantity in updates.items():
            if item in self.current_stock:
                self.current_stock[item] += quantity
        
        return {
            "status": "updated",
            "new_levels": self.current_stock
        }
    
    async def consume_stock(self, items: List[Dict]) -> Dict:
        """Consume stock for an order"""
        for item in items:
            required_ingredients = self._get_required_ingredients(
                item.get("name", ""), 
                item.get("quantity", 1)
            )
            
            for ingredient, amount in required_ingredients.items():
                if ingredient in self.current_stock:
                    self.current_stock[ingredient] -= amount
        
        return {
            "status": "consumed",
            "remaining_stock": self.current_stock
        }
