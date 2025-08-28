"""
Purchase Order System for RestaurantSync
Based on f.md configuration requirements
"""

import asyncio
import json
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from pydantic import BaseModel
import httpx

class POItem(BaseModel):
    """Purchase Order Item"""
    name: str
    quantity: int
    unit_price: float
    supplier: str
    reason: str

class PurchaseOrder(BaseModel):
    """Purchase Order Model"""
    po_id: str
    status: str  # draft, pending_approval, approved, ordered, delivered
    items: List[POItem]
    total: float
    supplier: str
    delivery_date: str
    created_by: str
    created_at: str
    approved_by: Optional[str] = None
    approved_at: Optional[str] = None
    calendar_event_id: Optional[str] = None

class POSystem:
    """Purchase Order Management System"""
    
    def __init__(self):
        self.purchase_orders = {}
        self.slack_webhook_url = None
        self.google_calendar_id = None
    
    async def propose_po(self, items: List[POItem], reason: str, created_by: str) -> PurchaseOrder:
        """Create a PO draft for approval"""
        po_id = f"PO_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        total = sum(item.quantity * item.unit_price for item in items)
        supplier = items[0].supplier if items else "Unknown Supplier"
        
        po = PurchaseOrder(
            po_id=po_id,
            status="draft",
            items=items,
            total=total,
            supplier=supplier,
            delivery_date=(datetime.now() + timedelta(days=3)).strftime('%Y-%m-%d'),
            created_by=created_by,
            created_at=datetime.now().isoformat()
        )
        
        self.purchase_orders[po_id] = po
        
        # Send to Slack for approval
        await self.send_slack_approval(po)
        
        return po
    
    async def send_slack_approval(self, po: PurchaseOrder) -> bool:
        """Send PO approval request to Slack"""
        try:
            slack_message = {
                "text": f"🛒 Purchase Order Approval Required",
                "attachments": [
                    {
                        "color": "#36a64f",
                        "title": f"PO #{po.po_id}",
                        "fields": [
                            {"title": "Supplier", "value": po.supplier, "short": True},
                            {"title": "Total", "value": f"${po.total:.2f}", "short": True},
                            {"title": "Delivery Date", "value": po.delivery_date, "short": True},
                            {"title": "Items", "value": "\n".join([f"• {item.name} x{item.quantity}" for item in po.items]), "short": False}
                        ],
                        "actions": [
                            {
                                "name": "approve",
                                "text": "✅ Approve",
                                "type": "button",
                                "value": po.po_id,
                                "style": "primary"
                            },
                            {
                                "name": "reject",
                                "text": "❌ Reject",
                                "type": "button",
                                "value": po.po_id,
                                "style": "danger"
                            }
                        ]
                    }
                ]
            }
            
            # In a real implementation, this would send to actual Slack
            print(f"📤 Slack approval message sent for PO {po.po_id}")
            print(f"   Message: {json.dumps(slack_message, indent=2)}")
            
            return True
            
        except Exception as e:
            print(f"❌ Failed to send Slack approval: {e}")
            return False
    
    async def handle_slack_interaction(self, payload: Dict) -> Dict:
        """Handle Slack interaction for PO approval/rejection"""
        try:
            actions = payload.get("actions", [])
            if not actions:
                return {"error": "No actions found in payload"}
            
            action = actions[0]
            po_id = action.get("value")
            action_name = action.get("name")
            
            if not po_id or po_id not in self.purchase_orders:
                return {"error": f"Invalid PO ID: {po_id}"}
            
            po = self.purchase_orders[po_id]
            
            if action_name == "approve":
                return await self.approve_po(po_id, "slack_user")
            elif action_name == "reject":
                return await self.reject_po(po_id, "slack_user")
            else:
                return {"error": f"Unknown action: {action_name}"}
                
        except Exception as e:
            return {"error": f"Failed to handle Slack interaction: {e}"}
    
    async def approve_po(self, po_id: str, approved_by: str) -> Dict:
        """Approve a purchase order"""
        if po_id not in self.purchase_orders:
            return {"error": f"PO not found: {po_id}"}
        
        po = self.purchase_orders[po_id]
        po.status = "Ordered"
        po.approved_by = approved_by
        po.approved_at = datetime.now().isoformat()
        
        # Create calendar event for delivery
        calendar_event_id = await self.create_calendar_event(po)
        po.calendar_event_id = calendar_event_id
        
        print(f"✅ PO {po_id} approved by {approved_by}")
        print(f"   Calendar event created: {calendar_event_id}")
        
        return {
            "success": True,
            "po_id": po_id,
            "status": "Ordered",
            "calendar_event_id": calendar_event_id
        }
    
    async def reject_po(self, po_id: str, rejected_by: str) -> Dict:
        """Reject a purchase order"""
        if po_id not in self.purchase_orders:
            return {"error": f"PO not found: {po_id}"}
        
        po = self.purchase_orders[po_id]
        po.status = "rejected"
        
        print(f"❌ PO {po_id} rejected by {rejected_by}")
        
        return {
            "success": True,
            "po_id": po_id,
            "status": "rejected"
        }
    
    async def create_calendar_event(self, po: PurchaseOrder) -> str:
        """Create Google Calendar event for delivery"""
        try:
            # In a real implementation, this would use Google Calendar API
            event_id = f"cal_event_{po.po_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            
            event_data = {
                "summary": f"Delivery: PO {po.po_id}",
                "description": f"Purchase Order Delivery\nSupplier: {po.supplier}\nItems: {len(po.items)}",
                "start": {
                    "dateTime": f"{po.delivery_date}T10:00:00",
                    "timeZone": "America/New_York"
                },
                "end": {
                    "dateTime": f"{po.delivery_date}T11:00:00",
                    "timeZone": "America/New_York"
                }
            }
            
            print(f"📅 Calendar event created: {event_id}")
            print(f"   Event data: {json.dumps(event_data, indent=2)}")
            
            return event_id
            
        except Exception as e:
            print(f"❌ Failed to create calendar event: {e}")
            return "failed"
    
    async def get_po_status(self, po_id: str) -> Optional[PurchaseOrder]:
        """Get PO status by ID"""
        return self.purchase_orders.get(po_id)
    
    async def list_pos(self, status: Optional[str] = None) -> List[PurchaseOrder]:
        """List all POs, optionally filtered by status"""
        if status:
            return [po for po in self.purchase_orders.values() if po.status == status]
        return list(self.purchase_orders.values())

# Global PO system instance
po_system = POSystem()

# FastAPI endpoints would be added here
async def propose_po_endpoint(items: List[POItem], reason: str, created_by: str):
    """FastAPI endpoint for proposing a PO"""
    return await po_system.propose_po(items, reason, created_by)

async def slack_interaction_endpoint(payload: Dict):
    """FastAPI endpoint for handling Slack interactions"""
    return await po_system.handle_slack_interaction(payload)

async def get_po_status_endpoint(po_id: str):
    """FastAPI endpoint for getting PO status"""
    return await po_system.get_po_status(po_id)
