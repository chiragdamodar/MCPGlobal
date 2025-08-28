"""
Supplier Communication System
Complete PO workflow: Send → Confirm → GRN → Reconcile
"""

import asyncio
import json
import uuid
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from pydantic import BaseModel
import hashlib
import re
from dataclasses import dataclass

# Data Models
class POOutbox(BaseModel):
    """PO outbound message tracking"""
    id: str
    po_id: str
    channel: str  # "email" or "whatsapp"
    to: str
    status: str  # "pending", "sent", "failed"
    message_id: Optional[str] = None
    last_attempt_at: Optional[str] = None
    retry_count: int = 0
    content: str = ""
    created_at: str

class POConfirmation(BaseModel):
    """Supplier confirmation tracking"""
    id: str
    po_id: str
    supplier_id: str
    confirmed_date: Optional[str] = None
    confirmed_qty_json: str = "{}"  # JSON string of {sku: qty}
    notes: str = ""
    raw_message: str = ""
    confidence: float = 0.0
    created_at: str

class GRNLine(BaseModel):
    """Goods Receipt Note line item"""
    sku: str
    name: str
    ordered_qty: float
    delivered_qty: float
    unit_price: float
    variance_qty: float = 0.0
    variance_value: float = 0.0

class GRN(BaseModel):
    """Goods Receipt Note"""
    id: str
    po_id: str
    delivery_date: str
    lines: List[GRNLine]
    variance_json: str = "{}"  # Summary variances
    status: str  # "Delivered as ordered", "Short-delivered", "Over-delivered"
    total_ordered_value: float = 0.0
    total_delivered_value: float = 0.0
    variance_value: float = 0.0
    created_at: str
    created_by: str

class SupplierReply(BaseModel):
    """Parsed supplier reply"""
    date: Optional[str] = None
    lines: List[Dict] = []  # Changed from Dict[str, any] to Dict
    notes: str = ""
    confidence: float = 0.0

@dataclass
class EmailConfig:
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    username: str = "restaurant@example.com"
    password: str = "your_app_password"
    from_name: str = "RestaurantSync"

class SupplierCommunicationSystem:
    """Complete supplier communication and GRN system"""
    
    def __init__(self):
        self.po_outbox = {}  # In production: database
        self.po_confirmations = {}
        self.grn_records = {}
        self.email_config = EmailConfig()
        
        # SKU mapping for parsing
        self.sku_map = {
            "tomatoes": "ITEM001", "tomato": "ITEM001",
            "onions": "ITEM002", "onion": "ITEM002", 
            "mozzarella": "ITEM003", "cheese": "ITEM003",
            "olive oil": "ITEM004", "oil": "ITEM004",
            "pizza dough": "ITEM005", "dough": "ITEM005",
            "chicken": "ITEM006", "chicken breast": "ITEM006",
            "garlic": "ITEM007",
            "basil": "ITEM008",
            "paneer": "ITEM009",
            "canned tomatoes": "ITEM010"
        }

    def generate_po_email_content(self, po_data: Dict) -> str:
        """Generate email content for PO"""
        lines_text = ""
        for item in po_data.get("items", []):
            lines_text += f"{item.get('sku', '')} {item.get('name', '')}: {item.get('quantity', '')} {item.get('unit', 'pcs')} @ ₹{item.get('unit_price', 0)}\n"
        
        content = f"""Subject: PO #{po_data['po_id']} – RestaurantSync → {po_data.get('supplier', 'Supplier')}

Hi {po_data.get('supplier', 'Supplier')},

Please confirm:
- Delivery date: {po_data.get('delivery_date', 'TBD')}
- Lines:
{lines_text}
Total: ₹{po_data.get('total', 0):.2f}

Reply with:
CONFIRM YYYY-MM-DD
SKU QUANTITY
...

Example:
CONFIRM 2025-08-30
ITEM001 14
ITEM009 2

Thanks,
RestaurantSync Team"""
        
        return content

    def generate_whatsapp_template_content(self, po_data: Dict) -> str:
        """Generate WhatsApp template content"""
        top_items = po_data.get("items", [])[:3]  # Top 3 items
        items_text = ", ".join([f"{item.get('name', '')} {item.get('quantity', '')}{item.get('unit', 'pcs')}" 
                               for item in top_items])
        
        if len(po_data.get("items", [])) > 3:
            items_text += f" + {len(po_data.get('items', [])) - 3} more items"
            
        content = f"""🛒 PO #{po_data['po_id']}
📅 Delivery: {po_data.get('delivery_date', 'TBD')}
📦 Items: {items_text}
💰 Total: ₹{po_data.get('total', 0):.2f}

Reply: CONFIRM YYYY-MM-DD
Then list quantities for each item."""
        
        return content

    async def send_po_email(self, po_data: Dict, to_email: str) -> Dict:
        """Send PO via email"""
        try:
            content = self.generate_po_email_content(po_data)
            
            # Mock email send - in production use actual SMTP/SES/SendGrid
            print(f"📧 Email sent to {to_email}")
            print(f"Subject: PO #{po_data['po_id']} - Confirmation Required")
            print(f"Content: {content}")
            
            # Real implementation would use:
            # - AWS SES: boto3 client.send_email()
            # - SendGrid: sendgrid client
            # - SMTP: smtplib with proper email formatting
            
            message_id = f"email_{uuid.uuid4().hex[:8]}"
            
            return {
                "status": "sent",
                "message_id": message_id,
                "channel": "email",
                "content": content
            }
            
        except Exception as e:
            return {
                "status": "failed", 
                "error": str(e),
                "channel": "email"
            }

    async def send_po_whatsapp(self, po_data: Dict, to_phone: str) -> Dict:
        """Send PO via WhatsApp Business API"""
        try:
            content = self.generate_whatsapp_template_content(po_data)
            
            # Mock WhatsApp send - in production use Meta Cloud API
            print(f"📱 WhatsApp sent to {to_phone}")
            print(f"Content: {content}")
            
            # Real implementation:
            # headers = {"Authorization": f"Bearer {WHATSAPP_ACCESS_TOKEN}"}
            # payload = {
            #     "messaging_product": "whatsapp",
            #     "to": to_phone,
            #     "type": "text", 
            #     "text": {"body": content}
            # }
            # async with httpx.AsyncClient() as client:
            #     response = await client.post(f"https://graph.facebook.com/v19.0/{PHONE_NUMBER_ID}/messages",
            #                                json=payload, headers=headers)
            
            message_id = f"whatsapp_{uuid.uuid4().hex[:8]}"
            
            return {
                "status": "sent",
                "message_id": message_id,
                "channel": "whatsapp",
                "content": content
            }
            
        except Exception as e:
            return {
                "status": "failed",
                "error": str(e), 
                "channel": "whatsapp"
            }

    async def send_po_to_supplier(self, po_id: str, channels: List[str], 
                                 supplier_email: str = None, supplier_phone: str = None) -> List[Dict]:
        """Send PO to supplier via multiple channels"""
        # Get PO data (in production, fetch from database)
        from api.po_system import po_system
        po = await po_system.get_po_status(po_id)
        if not po:
            return [{"status": "failed", "error": "PO not found"}]
            
        po_data = {
            "po_id": po.po_id,
            "supplier": po.supplier,
            "delivery_date": po.delivery_date,
            "total": po.total,
            "items": [
                {
                    "sku": item.name.replace("Item ", "ITEM"),  # Convert back to SKU
                    "name": item.name,
                    "quantity": item.quantity,
                    "unit": "kg",  # Default unit
                    "unit_price": item.unit_price
                } for item in po.items
            ]
        }
        
        results = []
        
        # Send via email
        if "email" in channels and supplier_email:
            result = await self.send_po_email(po_data, supplier_email)
            
            # Track in outbox
            outbox_entry = POOutbox(
                id=uuid.uuid4().hex,
                po_id=po_id,
                channel="email",
                to=supplier_email,
                status=result["status"],
                message_id=result.get("message_id"),
                last_attempt_at=datetime.now().isoformat(),
                content=result.get("content", ""),
                created_at=datetime.now().isoformat()
            )
            self.po_outbox[outbox_entry.id] = outbox_entry
            results.append(result)
            
        # Send via WhatsApp
        if "whatsapp" in channels and supplier_phone:
            result = await self.send_po_whatsapp(po_data, supplier_phone)
            
            # Track in outbox
            outbox_entry = POOutbox(
                id=uuid.uuid4().hex,
                po_id=po_id,
                channel="whatsapp", 
                to=supplier_phone,
                status=result["status"],
                message_id=result.get("message_id"),
                last_attempt_at=datetime.now().isoformat(),
                content=result.get("content", ""),
                created_at=datetime.now().isoformat()
            )
            self.po_outbox[outbox_entry.id] = outbox_entry
            results.append(result)
            
        return results

    async def parse_supplier_reply(self, message: str, use_premium: bool = False) -> SupplierReply:
        """Parse supplier confirmation reply using LLM"""
        
        # Try basic pattern matching first
        basic_result = self.parse_reply_basic(message)
        if basic_result.confidence > 0.7:
            return basic_result
            
        # Mock LLM parsing - in production, call actual LLM
        system_prompt = """Extract supplier confirmation from text.
Output JSON:
{"date":"YYYY-MM-DD|null","lines":[{"sku":string,"qty":number}], "notes":string, "confidence":0-1}
Only output JSON."""

        # Simulate LLM response based on message patterns
        parsed = SupplierReply()
        
        # Extract date
        date_match = re.search(r'(\d{4}-\d{2}-\d{2})', message)
        if not date_match:
            date_match = re.search(r'(\d{1,2})[/-](\d{1,2})[/-](\d{4})', message)
            if date_match:
                day, month, year = date_match.groups()
                parsed.date = f"{year}-{month.zfill(2)}-{day.zfill(2)}"
        else:
            parsed.date = date_match.group(1)
            
        # Extract quantities with SKU mapping
        lines = []
        words = message.lower().split()
        
        for i, word in enumerate(words):
            if word in self.sku_map:
                sku = self.sku_map[word]
                # Look for quantity in next few words
                qty = None
                for j in range(i+1, min(i+4, len(words))):
                    try:
                        qty = float(words[j])
                        break
                    except ValueError:
                        continue
                        
                if qty:
                    lines.append({"sku": sku, "qty": qty})
                    
        parsed.lines = lines
        parsed.confidence = 0.8 if parsed.date and lines else 0.3
        parsed.notes = message
        
        return parsed

    def parse_reply_basic(self, message: str) -> SupplierReply:
        """Basic pattern matching for supplier replies"""
        result = SupplierReply()
        
        # Check for CONFIRM keyword
        if "confirm" not in message.lower():
            result.confidence = 0.1
            return result
            
        # Extract date patterns
        date_patterns = [
            r'confirm\s+(\d{4}-\d{2}-\d{2})',
            r'(\d{4}-\d{2}-\d{2})',
            r'(\d{1,2})[/-](\d{1,2})[/-](\d{4})'
        ]
        
        for pattern in date_patterns:
            match = re.search(pattern, message.lower())
            if match:
                if len(match.groups()) == 1:
                    result.date = match.group(1)
                else:
                    day, month, year = match.groups()
                    result.date = f"{year}-{month.zfill(2)}-{day.zfill(2)}"
                break
                
        # Extract item quantities
        lines = []
        item_pattern = r'(item\d{3}|\w+)\s+(\d+(?:\.\d+)?)'
        matches = re.findall(item_pattern, message.lower())
        
        for item, qty in matches:
            if item.startswith('item') and len(item) == 7:  # ITEM001 format
                sku = item.upper()
            else:
                sku = self.sku_map.get(item)
                
            if sku:
                lines.append({"sku": sku, "qty": float(qty)})
                
        result.lines = lines
        result.confidence = 0.8 if result.date and lines else 0.4
        result.notes = message
        
        return result

    async def process_supplier_inbound(self, message: str, sender: str, channel: str, po_id: str = None) -> Dict:
        """Process inbound supplier message"""
        try:
            # Parse the reply
            parsed = await self.parse_supplier_reply(message)
            
            # If no PO ID provided, try to extract from message
            if not po_id:
                po_match = re.search(r'po[#\s]*(\w+)', message.lower())
                if po_match:
                    po_id = po_match.group(1).upper()
                    
            if not po_id:
                return {"status": "error", "error": "Could not identify PO from message"}
                
            # Store confirmation
            confirmation = POConfirmation(
                id=uuid.uuid4().hex,
                po_id=po_id,
                supplier_id=sender,
                confirmed_date=parsed.date,
                confirmed_qty_json=json.dumps({line["sku"]: line["qty"] for line in parsed.lines}),
                notes=parsed.notes,
                raw_message=message,
                confidence=parsed.confidence,
                created_at=datetime.now().isoformat()
            )
            
            self.po_confirmations[confirmation.id] = confirmation
            
            # Update PO status if confidence is high enough
            if parsed.confidence > 0.6:
                # Update calendar event with confirmed date
                if parsed.date:
                    await self.update_delivery_calendar(po_id, parsed.date)
                    
                return {
                    "status": "confirmed",
                    "po_id": po_id,
                    "confirmed_date": parsed.date,
                    "confirmed_items": len(parsed.lines),
                    "confidence": parsed.confidence
                }
            else:
                return {
                    "status": "low_confidence",
                    "po_id": po_id,
                    "confidence": parsed.confidence,
                    "message": "Please reply with: CONFIRM YYYY-MM-DD followed by SKU quantities"
                }
                
        except Exception as e:
            return {"status": "error", "error": str(e)}

    async def update_delivery_calendar(self, po_id: str, confirmed_date: str):
        """Update calendar event with confirmed delivery date"""
        # Mock calendar update - in production, update actual calendar
        print(f"📅 Updated delivery calendar for PO {po_id} to {confirmed_date}")
        
        # Real implementation would update Google Calendar API
        return f"cal_event_{po_id}_updated"

    async def create_grn(self, po_id: str, delivery_date: str, delivered_items: List[Dict], 
                        created_by: str) -> GRN:
        """Create Goods Receipt Note"""
        from api.po_system import po_system
        po = await po_system.get_po_status(po_id)
        if not po:
            raise ValueError("PO not found")
            
        grn_id = f"GRN_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        lines = []
        total_ordered_value = 0
        total_delivered_value = 0
        
        # Map delivered items to ordered items
        delivered_map = {item["sku"]: item["qty"] for item in delivered_items}
        
        for po_item in po.items:
            sku = po_item.name.replace("Item ", "ITEM")  # Convert to SKU
            ordered_qty = po_item.quantity
            delivered_qty = delivered_map.get(sku, 0)
            unit_price = po_item.unit_price
            
            variance_qty = delivered_qty - ordered_qty
            variance_value = variance_qty * unit_price
            
            line = GRNLine(
                sku=sku,
                name=po_item.name,
                ordered_qty=ordered_qty,
                delivered_qty=delivered_qty,
                unit_price=unit_price,
                variance_qty=variance_qty,
                variance_value=variance_value
            )
            lines.append(line)
            
            total_ordered_value += ordered_qty * unit_price
            total_delivered_value += delivered_qty * unit_price
            
        # Determine status
        has_shortages = any(line.variance_qty < 0 for line in lines)
        has_overages = any(line.variance_qty > 0 for line in lines)
        
        if has_shortages:
            status = "Short-delivered"
        elif has_overages:
            status = "Over-delivered"  
        else:
            status = "Delivered as ordered"
            
        grn = GRN(
            id=grn_id,
            po_id=po_id,
            delivery_date=delivery_date,
            lines=lines,
            status=status,
            total_ordered_value=total_ordered_value,
            total_delivered_value=total_delivered_value,
            variance_value=total_delivered_value - total_ordered_value,
            created_at=datetime.now().isoformat(),
            created_by=created_by
        )
        
        self.grn_records[grn_id] = grn
        return grn

    async def reconcile_grn(self, grn_id: str) -> Dict:
        """Reconcile GRN and compute final variances"""
        grn = self.grn_records.get(grn_id)
        if not grn:
            return {"status": "error", "error": "GRN not found"}
            
        variances = {
            "total_variance_value": grn.variance_value,
            "lines": []
        }
        
        for line in grn.lines:
            if line.variance_qty != 0:
                variances["lines"].append({
                    "sku": line.sku,
                    "name": line.name,
                    "variance_qty": line.variance_qty,
                    "variance_value": line.variance_value,
                    "impact": "shortage" if line.variance_qty < 0 else "overage"
                })
                
        grn.variance_json = json.dumps(variances)
        
        return {
            "status": "reconciled",
            "grn_id": grn_id,
            "total_variance": grn.variance_value,
            "status_summary": grn.status,
            "line_variances": len(variances["lines"])
        }

    def get_po_thread(self, po_id: str) -> Dict:
        """Get complete communication thread for PO"""
        outbound = [msg for msg in self.po_outbox.values() if msg.po_id == po_id]
        confirmations = [conf for conf in self.po_confirmations.values() if conf.po_id == po_id]
        grns = [grn for grn in self.grn_records.values() if grn.po_id == po_id]
        
        return {
            "po_id": po_id,
            "outbound_messages": [msg.dict() for msg in outbound],
            "confirmations": [conf.dict() for conf in confirmations],
            "grns": [grn.dict() for grn in grns],
            "timeline": self.build_timeline(outbound, confirmations, grns)
        }

    def build_timeline(self, outbound, confirmations, grns) -> List[Dict]:
        """Build chronological timeline of PO events"""
        events = []
        
        for msg in outbound:
            events.append({
                "timestamp": msg.last_attempt_at or msg.created_at,
                "type": "sent",
                "channel": msg.channel,
                "status": msg.status,
                "details": f"PO sent via {msg.channel} to {msg.to}"
            })
            
        for conf in confirmations:
            events.append({
                "timestamp": conf.created_at,
                "type": "confirmation",
                "status": "confirmed" if conf.confidence > 0.6 else "unclear",
                "details": f"Supplier confirmed for {conf.confirmed_date}" if conf.confirmed_date else "Unclear confirmation"
            })
            
        for grn in grns:
            events.append({
                "timestamp": grn.created_at,
                "type": "grn",
                "status": grn.status.lower().replace(" ", "_"),
                "details": f"GRN created - {grn.status}"
            })
            
        return sorted(events, key=lambda x: x["timestamp"])

# Global instance
supplier_comm_system = SupplierCommunicationSystem()