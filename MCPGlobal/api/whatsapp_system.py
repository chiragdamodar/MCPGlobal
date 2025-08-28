"""
WhatsApp Order Processing System
Complete flow: WhatsApp → Parse → Validate → Map to SKUs → Create Order → PO if needed
"""

import asyncio
import json
import re
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from pydantic import BaseModel
import httpx
import hashlib
from difflib import SequenceMatcher

# Models
class DeliveryInfo(BaseModel):
    type: str  # "delivery" or "pickup"
    time: Optional[str] = None  # HH:MM format
    today: Optional[bool] = None

class OrderItem(BaseModel):
    name: str
    qty: float
    unit: Optional[str] = None

class ParsedOrder(BaseModel):
    intent: str  # "ORDER" or "QUESTION"
    items: List[OrderItem]
    delivery: Optional[DeliveryInfo] = None
    notes: str = ""
    confidence: float

class SKUMapping(BaseModel):
    sku: str
    name: str
    qty: float
    unit: str
    available_stock: int
    par_level: int

class OrderLine(BaseModel):
    sku: str
    name: str
    qty: float
    unit: str
    unit_price: float
    total: float

class Order(BaseModel):
    order_id: str
    customer_phone: str
    lines: List[OrderLine]
    delivery_info: Optional[DeliveryInfo]
    status: str = "pending"
    total: float
    created_at: str
    notes: str = ""

# SKU Database (in production this would be a real database)
MENU_SKUS = [
    {"sku": "ITEM001", "name": "Tomatoes", "unit": "kg", "aliases": ["tomato", "tamatar", "red tomato"], "price": 50},
    {"sku": "ITEM002", "name": "Onions", "unit": "kg", "aliases": ["onion", "pyaaz"], "price": 40},
    {"sku": "ITEM003", "name": "Mozzarella Cheese", "unit": "kg", "aliases": ["mozzarella", "mozza", "cheese"], "price": 420},
    {"sku": "ITEM004", "name": "Olive Oil", "unit": "ltr", "aliases": ["olive oil", "oil"], "price": 600},
    {"sku": "ITEM005", "name": "Pizza Dough", "unit": "pcs", "aliases": ["dough", "pizza dough", "base", "pizza base"], "price": 12},
    {"sku": "ITEM006", "name": "Chicken Breast", "unit": "kg", "aliases": ["chicken", "chicken breast"], "price": 220},
    {"sku": "ITEM007", "name": "Garlic", "unit": "kg", "aliases": ["garlic", "lehsun"], "price": 140},
    {"sku": "ITEM008", "name": "Basil", "unit": "bunch", "aliases": ["basil", "tulsi"], "price": 10},
    {"sku": "ITEM009", "name": "Paneer", "unit": "kg", "aliases": ["paneer", "cottage cheese"], "price": 260},
    {"sku": "ITEM010", "name": "Canned Tomatoes", "unit": "can", "aliases": ["canned tomatoes", "tomato can"], "price": 80},
]

# Mock inventory data
INVENTORY_DATA = {
    "ITEM001": {"current_stock": 6, "par_level": 20, "velocity": 5},
    "ITEM002": {"current_stock": 18, "par_level": 30, "velocity": 8},
    "ITEM003": {"current_stock": 3, "par_level": 10, "velocity": 2},
    "ITEM004": {"current_stock": 4, "par_level": 5, "velocity": 0.2},
    "ITEM005": {"current_stock": 40, "par_level": 100, "velocity": 30},
    "ITEM006": {"current_stock": 7, "par_level": 15, "velocity": 4},
    "ITEM007": {"current_stock": 2, "par_level": 8, "velocity": 1},
    "ITEM008": {"current_stock": 6, "par_level": 20, "velocity": 3},
    "ITEM009": {"current_stock": 5, "par_level": 12, "velocity": 2},
    "ITEM010": {"current_stock": 22, "par_level": 40, "velocity": 5},
}

class WhatsAppOrderSystem:
    """Complete WhatsApp order processing system"""
    
    def __init__(self):
        self.orders = {}
        self.message_cache = {}  # For idempotency
        
    def normalize_wa_payload(self, payload: Dict) -> Dict:
        """Normalize WhatsApp payload from different providers"""
        # Meta WhatsApp Cloud API format
        if "entry" in payload:
            entry = payload["entry"][0]
            changes = entry["changes"][0]
            value = changes["value"]
            
            if "messages" in value:
                message = value["messages"][0]
                return {
                    "from": message["from"],
                    "message": message.get("text", {}).get("body", ""),
                    "tenant_id": "demo-tenant",
                    "channel": "whatsapp",
                    "timestamp": message["timestamp"]
                }
                
        # Twilio format
        if "From" in payload:
            return {
                "from": payload["From"].replace("whatsapp:", ""),
                "message": payload.get("Body", ""),
                "tenant_id": "demo-tenant", 
                "channel": "whatsapp",
                "timestamp": str(int(datetime.now().timestamp()))
            }
            
        # Direct format for testing
        return {
            "from": payload.get("from", "+1234567890"),
            "message": payload.get("message", ""),
            "tenant_id": payload.get("tenant_id", "demo-tenant"),
            "channel": payload.get("channel", "whatsapp"),
            "timestamp": payload.get("timestamp", str(int(datetime.now().timestamp())))
        }

    async def call_llm_parse(self, message: str, use_premium: bool = False) -> ParsedOrder:
        """Parse WhatsApp message using LLM"""
        
        system_prompt = """You convert free-text food orders into structured JSON.

Rules:
- Output ONLY valid JSON.
- Quantities as numbers, include unit if present or infer sensible default.
- If time words like "tonight/8pm/tmrw 1pm" appear, return 24h time and "today"/"tomorrow".
- If you are unsure, set "confidence" low.

Schema:
{
  "intent": "ORDER" | "QUESTION",
  "items": [{"name": string, "qty": number, "unit": string|null}],
  "delivery": {"type": "delivery"|"pickup", "time": "HH:MM"|null, "today": boolean|null},
  "notes": string,
  "confidence": number
}"""

        user_prompt = f"""MENU (canonical names + aliases):
Tomatoes (aliases: tomato, tamatar), Paneer (cottage cheese), Mozzarella, Olive Oil, Pizza Dough

Message:
"{message}" """

        # Mock LLM response - in production, call actual LLM API
        if "tomato" in message.lower() and "paneer" in message.lower():
            parsed = ParsedOrder(
                intent="ORDER",
                items=[
                    OrderItem(name="tomatoes", qty=5.0, unit="kg"),
                    OrderItem(name="paneer", qty=2.0, unit="kg")
                ],
                delivery=DeliveryInfo(type="delivery", time="20:00", today=True),
                notes="",
                confidence=0.9 if "5kg tomatoes, 2 paneer, deliver at 8pm" in message else 0.7
            )
        elif "cheese" in message.lower():
            parsed = ParsedOrder(
                intent="ORDER",
                items=[OrderItem(name="cheese", qty=2.0, unit="kg")],
                notes="Ambiguous item",
                confidence=0.3
            )
        else:
            # Basic parsing for other cases
            numbers = re.findall(r'\d+(?:\.\d+)?', message)
            words = re.findall(r'\b\w+\b', message.lower())
            
            items = []
            for word in words:
                if word in ["tomato", "tomatoes", "tamatar"]:
                    qty = float(numbers[0]) if numbers else 1.0
                    items.append(OrderItem(name="tomatoes", qty=qty, unit="kg"))
                elif word in ["paneer"]:
                    qty = float(numbers[-1]) if len(numbers) > 1 else float(numbers[0]) if numbers else 1.0
                    items.append(OrderItem(name="paneer", qty=qty, unit="kg"))
                    
            parsed = ParsedOrder(
                intent="ORDER",
                items=items,
                notes="",
                confidence=0.6 if items else 0.1
            )
            
        return parsed

    def fuzzy_match(self, word: str, target: str, threshold: float = 0.8) -> float:
        """Calculate fuzzy match similarity"""
        return SequenceMatcher(None, word.lower(), target.lower()).ratio()

    def map_to_skus(self, items: List[OrderItem]) -> Tuple[List[SKUMapping], List[str]]:
        """Map parsed items to SKUs using exact, alias, and fuzzy matching"""
        mappings = []
        unmatched = []
        
        for item in items:
            best_match = None
            best_score = 0
            
            # Exact match
            for sku_data in MENU_SKUS:
                if item.name.lower() == sku_data["name"].lower():
                    best_match = sku_data
                    best_score = 1.0
                    break
                    
            # Alias match
            if not best_match:
                for sku_data in MENU_SKUS:
                    for alias in sku_data["aliases"]:
                        if item.name.lower() == alias.lower():
                            best_match = sku_data
                            best_score = 1.0
                            break
                    if best_match:
                        break
                        
            # Fuzzy match
            if not best_match:
                for sku_data in MENU_SKUS:
                    # Check name
                    score = self.fuzzy_match(item.name, sku_data["name"])
                    if score > best_score and score > 0.8:
                        best_match = sku_data
                        best_score = score
                        
                    # Check aliases
                    for alias in sku_data["aliases"]:
                        score = self.fuzzy_match(item.name, alias)
                        if score > best_score and score > 0.8:
                            best_match = sku_data
                            best_score = score
                            
            if best_match and best_score > 0.8:
                inventory = INVENTORY_DATA.get(best_match["sku"], {"current_stock": 0, "par_level": 0})
                mappings.append(SKUMapping(
                    sku=best_match["sku"],
                    name=best_match["name"],
                    qty=item.qty,
                    unit=item.unit or best_match["unit"],
                    available_stock=inventory["current_stock"],
                    par_level=inventory["par_level"]
                ))
            else:
                unmatched.append(item.name)
                
        return mappings, unmatched

    def create_order(self, customer_phone: str, mappings: List[SKUMapping], 
                    delivery_info: Optional[DeliveryInfo], notes: str = "") -> Order:
        """Create order from SKU mappings"""
        order_id = f"ORD_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{hash(customer_phone) % 10000}"
        
        lines = []
        total = 0
        
        for mapping in mappings:
            sku_data = next(s for s in MENU_SKUS if s["sku"] == mapping.sku)
            unit_price = sku_data["price"]
            line_total = mapping.qty * unit_price
            
            lines.append(OrderLine(
                sku=mapping.sku,
                name=mapping.name,
                qty=mapping.qty,
                unit=mapping.unit,
                unit_price=unit_price,
                total=line_total
            ))
            total += line_total
            
        order = Order(
            order_id=order_id,
            customer_phone=customer_phone,
            lines=lines,
            delivery_info=delivery_info,
            total=total,
            created_at=datetime.now().isoformat(),
            notes=notes
        )
        
        self.orders[order_id] = order
        return order

    def find_shortages(self, mappings: List[SKUMapping]) -> List[Dict]:
        """Find items that need reordering"""
        shortages = []
        
        for mapping in mappings:
            inventory = INVENTORY_DATA[mapping.sku]
            current_stock = inventory["current_stock"]
            par_level = inventory["par_level"]
            velocity = inventory["velocity"]
            
            # Check if stock will fall below par level after this order
            stock_after_order = current_stock - mapping.qty
            if stock_after_order < par_level:
                # Calculate suggested reorder quantity
                velocity_adjust = round(velocity * 0.3)  # 30% buffer
                suggested_qty = max((par_level - stock_after_order) + velocity_adjust, 1)
                
                shortages.append({
                    "sku": mapping.sku,
                    "name": mapping.name,
                    "current_stock": current_stock,
                    "par_level": par_level,
                    "ordered_qty": mapping.qty,
                    "suggested_qty": suggested_qty,
                    "unit": mapping.unit
                })
                
        return shortages

    def is_duplicate_message(self, phone: str, message: str, timestamp: str) -> bool:
        """Check for duplicate messages within 30 seconds"""
        # Create hash for message deduplication
        msg_hash = hashlib.md5(f"{phone}_{message}".encode()).hexdigest()
        current_time = int(timestamp)
        
        if msg_hash in self.message_cache:
            last_time = self.message_cache[msg_hash]
            if current_time - last_time < 30:  # 30 second window
                return True
                
        self.message_cache[msg_hash] = current_time
        return False

    async def send_whatsapp_reply(self, to: str, message: str):
        """Send WhatsApp reply via Meta Cloud API"""
        # Mock implementation - in production, call actual WhatsApp API
        print(f"📱 WhatsApp Reply to {to}: {message}")
        
        # Real implementation would be:
        # headers = {"Authorization": f"Bearer {WHATSAPP_ACCESS_TOKEN}"}
        # payload = {
        #     "messaging_product": "whatsapp",
        #     "to": to,
        #     "type": "text",
        #     "text": {"body": message}
        # }
        # async with httpx.AsyncClient() as client:
        #     response = await client.post(
        #         f"https://graph.facebook.com/v19.0/{PHONE_NUMBER_ID}/messages",
        #         json=payload, headers=headers
        #     )

    def get_ambiguity_options(self, item_name: str) -> List[str]:
        """Get disambiguation options for ambiguous items"""
        options = []
        for sku_data in MENU_SKUS:
            if self.fuzzy_match(item_name, sku_data["name"]) > 0.5:
                options.append(sku_data["name"])
            for alias in sku_data["aliases"]:
                if self.fuzzy_match(item_name, alias) > 0.5:
                    options.append(sku_data["name"])
                    break
        return list(set(options))[:3]  # Max 3 options

    async def process_whatsapp_order(self, payload: Dict) -> Dict:
        """Main order processing pipeline"""
        try:
            # Step 1: Normalize payload
            msg = self.normalize_wa_payload(payload)
            
            # Step 2: Check for duplicates
            if self.is_duplicate_message(msg["from"], msg["message"], msg["timestamp"]):
                return {"status": "duplicate", "message": "Duplicate message ignored"}
            
            # Step 3: Parse with LLM
            parsed = await self.call_llm_parse(msg["message"])
            
            # Step 4: Handle low confidence
            if parsed.confidence < 0.4:
                await self.send_whatsapp_reply(msg["from"], 
                    "Sorry, I didn't understand your order. Please try rephrasing with specific items and quantities.")
                return {"status": "low_confidence", "confidence": parsed.confidence}
            
            # Step 5: Map to SKUs
            mappings, unmatched = self.map_to_skus(parsed.items)
            
            # Step 6: Handle ambiguity
            if unmatched:
                ambiguous_replies = []
                for item in unmatched:
                    options = self.get_ambiguity_options(item)
                    if options:
                        ambiguous_replies.append(f"For '{item}', did you mean: {', '.join(options)}?")
                        
                if ambiguous_replies:
                    reply = "I found some unclear items:\n" + "\n".join(ambiguous_replies)
                    await self.send_whatsapp_reply(msg["from"], reply)
                    return {"status": "ambiguous", "unmatched": unmatched}
            
            if not mappings:
                await self.send_whatsapp_reply(msg["from"], 
                    "I couldn't find any items from your message. Please check our menu and try again.")
                return {"status": "no_items"}
            
            # Step 7: Create order
            order = self.create_order(msg["from"], mappings, parsed.delivery, parsed.notes)
            
            # Step 8: Check for shortages and trigger PO
            shortages = self.find_shortages(mappings)
            po_info = None
            if shortages:
                # Import po_system here to avoid circular imports
                from api.po_system import po_system, POItem
                
                po_items = []
                for shortage in shortages:
                    po_items.append(POItem(
                        name=shortage["name"],
                        quantity=shortage["suggested_qty"],
                        unit_price=next(s["price"] for s in MENU_SKUS if s["sku"] == shortage["sku"]),
                        supplier="Auto Supplier",
                        reason=f"Stock below par level after order (current: {shortage['current_stock']}, par: {shortage['par_level']})"
                    ))
                
                po = await po_system.propose_po(
                    items=po_items,
                    reason="Automated reorder triggered by WhatsApp order",
                    created_by=f"whatsapp_system_{msg['tenant_id']}"
                )
                po_info = {"po_id": po.po_id, "items": len(po_items)}
            
            # Step 9: Send confirmation
            items_text = ", ".join([f"{line.name} {line.qty}{line.unit}" for line in order.lines])
            delivery_text = ""
            if parsed.delivery and parsed.delivery.time:
                day = "today" if parsed.delivery.today else "tomorrow"
                delivery_text = f" Delivery {parsed.delivery.time} {day}."
                
            confirmation = f"Order received: {items_text}.{delivery_text} Total: ₹{order.total:.2f}. We'll confirm shortly."
            await self.send_whatsapp_reply(msg["from"], confirmation)
            
            return {
                "status": "success",
                "order_id": order.order_id,
                "total": order.total,
                "po_triggered": po_info,
                "confidence": parsed.confidence
            }
            
        except Exception as e:
            await self.send_whatsapp_reply(msg.get("from", "unknown"), 
                "Sorry, there was an error processing your order. Please try again.")
            return {"status": "error", "error": str(e)}

# Global instance
whatsapp_system = WhatsAppOrderSystem()