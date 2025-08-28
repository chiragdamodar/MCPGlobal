from fastapi import FastAPI, WebSocket, Depends, HTTPException, Form
from fastapi.middleware.cors import CORSMiddleware
from typing import Optional, Dict, List
import asyncio
import json
import redis.asyncio as redis
from datetime import datetime
import os
from dotenv import load_dotenv

from agents.whatsapp_agent import WhatsAppOrderAgent
from agents.inventory_agent import InventoryAgent
from api.po_system import po_system, POItem
from api.whatsapp_system import whatsapp_system
from api.supplier_communication import supplier_comm_system
from api.routes.supplier import router as supplier_router

# Load environment variables
load_dotenv()

app = FastAPI(title="RestaurantSync API", version="1.0.0")

# Include routers
app.include_router(supplier_router)

# CORS for React dashboard
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],  # React dev server
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize Redis connection
redis_client = None

@app.on_event("startup")
async def startup_event():
    global redis_client
    redis_url = os.getenv('REDIS_URL', 'redis://localhost:6379')
    redis_client = redis.from_url(redis_url)

@app.on_event("shutdown")
async def shutdown_event():
    if redis_client:
        await redis_client.close()

# Dashboard endpoints
@app.get("/api/dashboard/summary")
async def dashboard_summary():
    """Main dashboard data matching React component structure"""
    return {
        "orders": {
            "pending": 5,
            "processing": 3,
            "completed": 42,
            "revenue": 1250.00
        },
        "inventory": {
            "low_stock": ["Mozzarella", "Tomatoes"],
            "adequate": 15,
            "surplus": 3
        },
        "agents": {
            "whatsapp": "active",
            "inventory": "active",
            "supplier": "idle",
            "marketing": "processing",
            "hiring": "idle"
        },
        "recent_activity": [
            {
                "timestamp": "2025-01-10T14:30:00",
                "agent": "whatsapp",
                "action": "Order #1234 received"
            },
            {
                "timestamp": "2025-01-10T14:31:00",
                "agent": "inventory",
                "action": "Stock check completed"
            },
        ]
    }

@app.post("/api/orders/whatsapp")
async def process_whatsapp_order(data: dict):
    """Process WhatsApp order matching front-end form structure"""
    try:
        agent = WhatsAppOrderAgent()
        result = await agent.process_order(
            customer_phone=data['phone'],
            message=data['message']
        )
        
        # Push to Redis for real-time updates
        if redis_client:
            await redis_client.publish("order_updates", json.dumps(result))
        
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/inventory/status")
async def get_inventory_status():
    """Get current inventory status"""
    try:
        agent = InventoryAgent()
        result = await agent.check_stock_levels()
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/inventory/update")
async def update_inventory(updates: Dict[str, int]):
    """Update inventory levels"""
    try:
        agent = InventoryAgent()
        result = await agent.update_stock(updates)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/agents/status")
async def get_agents_status():
    """Get status of all agents"""
    return {
        "whatsapp_agent": {
            "status": "active",
            "last_activity": datetime.utcnow().isoformat(),
            "scopes": ["orders.read", "orders.write", "inventory.read"]
        },
        "inventory_agent": {
            "status": "active",
            "last_activity": datetime.utcnow().isoformat(),
            "scopes": ["inventory.read", "inventory.write", "supplier.delegate"]
        },
        "supplier_agent": {
            "status": "idle",
            "last_activity": datetime.utcnow().isoformat(),
            "scopes": ["purchase.create", "purchase.read"]
        },
        "marketing_agent": {
            "status": "processing",
            "last_activity": datetime.utcnow().isoformat(),
            "scopes": ["customer.read", "promotion.create"]
        },
        "hiring_agent": {
            "status": "idle",
            "last_activity": datetime.utcnow().isoformat(),
            "scopes": ["applicant.read", "interview.schedule"]
        }
    }

@app.websocket("/ws/agents/{client_id}")
async def agent_websocket(websocket: WebSocket, client_id: str):
    """WebSocket for real-time agent updates to React dashboard"""
    await websocket.accept()
    
    if not redis_client:
        await websocket.close()
        return
    
    # Subscribe to Redis channels for real-time data
    pubsub = redis_client.pubsub()
    await pubsub.subscribe("agent_updates", "order_updates")
    
    try:
        while True:
            message = await pubsub.get_message(ignore_subscribe_messages=True)
            if message:
                # Send formatted for React state management
                await websocket.send_json({
                    "type": "AGENT_UPDATE",
                    "payload": json.loads(message["data"]),
                    "timestamp": datetime.utcnow().isoformat()
                })
    except Exception as e:
        print(f"WebSocket error: {e}")
    finally:
        await websocket.close()

@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": "RestaurantSync API",
        "version": "1.0.0",
        "status": "running",
        "docs": "/docs"
    }

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "services": {
            "api": "running",
            "redis": "connected" if redis_client else "disconnected"
        }
    }

# Purchase Order System Endpoints
@app.post("/api/po/propose")
async def propose_po(data: dict):
    """Propose a new Purchase Order"""
    try:
        # Extract items from the request
        items = []
        for item_data in data.get("items", []):
            # Mock data for testing - in real app this would come from inventory
            items.append(POItem(
                name=f"Item {item_data['sku']}",
                quantity=item_data["qty"],
                unit_price=10.0,  # Mock price
                supplier="Test Supplier",
                reason="Low stock detected"
            ))
        
        po = await po_system.propose_po(
            items=items,
            reason="Automated reorder from inventory agent",
            created_by=f"inventory_agent_{data.get('outlet_id', 'default')}"
        )
        
        return {"po_id": po.po_id, "status": po.status, "total": po.total}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/slack/interact")
async def slack_interaction(payload: str = Form(None)):
    """Handle Slack interaction webhooks"""
    try:
        # Handle form-encoded data from Slack
        if payload:
            payload_data = json.loads(payload)
        else:
            raise HTTPException(status_code=400, detail="No payload provided")
            
        # Extract PO ID from the action value
        actions = payload_data.get("actions", [])
        if actions:
            action_value = actions[0].get("value", "")
            if "approve|" in action_value:
                po_id = action_value.split("|")[1]
                result = await po_system.approve_po(po_id, "slack_user")
            elif "reject|" in action_value:
                po_id = action_value.split("|")[1]
                result = await po_system.reject_po(po_id, "slack_user")
            else:
                result = await po_system.handle_slack_interaction(payload_data)
        else:
            result = await po_system.handle_slack_interaction(payload_data)
            
        return result
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/po/{po_id}")
async def get_po_status(po_id: str):
    """Get Purchase Order status by ID"""
    try:
        po = await po_system.get_po_status(po_id)
        if not po:
            raise HTTPException(status_code=404, detail="Purchase Order not found")
        
        return {
            "po_id": po.po_id,
            "status": po.status,
            "total": po.total,
            "supplier": po.supplier,
            "delivery_date": po.delivery_date,
            "created_at": po.created_at,
            "approved_by": po.approved_by,
            "approved_at": po.approved_at
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# WhatsApp System Endpoints
@app.get("/api/wa/webhook")
async def whatsapp_webhook_verify(hub_mode: str = None, hub_verify_token: str = None, hub_challenge: str = None):
    """WhatsApp webhook verification endpoint"""
    # For Meta WhatsApp Cloud API verification
    if hub_mode == "subscribe" and hub_verify_token == "your_verify_token":
        return int(hub_challenge) if hub_challenge else {"status": "verified"}
    return {"error": "Verification failed"}

@app.post("/api/wa/webhook") 
async def whatsapp_webhook_receive(request: dict):
    """WhatsApp webhook receiver for incoming messages"""
    try:
        result = await whatsapp_system.process_whatsapp_order(request)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/wa/parse")
async def parse_message(body: dict):
    """Parse WhatsApp message using LLM"""
    try:
        text = body.get("message", "")
        use_premium = body.get("use_premium", False)
        result = await whatsapp_system.call_llm_parse(text, use_premium)
        return result.dict()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/orders/create")
async def create_order_endpoint(data: dict):
    """Create order from mapped SKUs"""
    try:
        from api.whatsapp_system import SKUMapping, DeliveryInfo
        
        # Convert data to SKUMapping objects
        mappings = []
        for item in data.get("mappings", []):
            mappings.append(SKUMapping(**item))
            
        delivery_info = None
        if data.get("delivery"):
            delivery_info = DeliveryInfo(**data["delivery"])
            
        order = whatsapp_system.create_order(
            customer_phone=data.get("customer_phone", ""),
            mappings=mappings,
            delivery_info=delivery_info,
            notes=data.get("notes", "")
        )
        
        return order.dict()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/orders/{order_id}")
async def get_order(order_id: str):
    """Get order by ID"""
    try:
        order = whatsapp_system.orders.get(order_id)
        if not order:
            raise HTTPException(status_code=404, detail="Order not found")
        return order.dict()
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/wa/test")
async def test_whatsapp_flow(message: dict):
    """Test endpoint for WhatsApp flow"""
    try:
        test_payload = {
            "from": message.get("from", "+919988776655"),
            "message": message.get("message", "5kg tomatoes, 2 paneer, deliver at 8pm"),
            "tenant_id": "demo-tenant",
            "channel": "whatsapp"
        }
        
        result = await whatsapp_system.process_whatsapp_order(test_payload)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# Supplier Communication Endpoints
@app.post("/api/po/send")
async def send_po_to_supplier(data: dict):
    """Send PO to supplier via email/WhatsApp"""
    try:
        po_id = data.get("po_id")
        channels = data.get("channels", ["email"])
        supplier_email = data.get("supplier_email")
        supplier_phone = data.get("supplier_phone")
        
        if not po_id:
            raise HTTPException(status_code=400, detail="po_id is required")
            
        results = await supplier_comm_system.send_po_to_supplier(
            po_id=po_id,
            channels=channels,
            supplier_email=supplier_email,
            supplier_phone=supplier_phone
        )
        
        # Send Slack notification
        sent_channels = [r["channel"] for r in results if r["status"] == "sent"]
        if sent_channels:
            await send_slack_notification(
                f"📤 PO #{po_id} sent to supplier via {', '.join(sent_channels)}",
                f"Supplier will confirm delivery date and quantities."
            )
            
        return {"status": "sent", "channels": sent_channels, "results": results}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/supplier/inbound")
async def supplier_inbound_webhook(data: dict):
    """Process inbound supplier messages (email/WhatsApp webhook)"""
    try:
        message = data.get("message", "")
        sender = data.get("sender", "")
        channel = data.get("channel", "email")
        po_id = data.get("po_id")
        
        result = await supplier_comm_system.process_supplier_inbound(
            message=message,
            sender=sender,
            channel=channel,
            po_id=po_id
        )
        
        # Send Slack notification for confirmations
        if result["status"] == "confirmed":
            await send_slack_notification(
                f"✅ Supplier confirmed PO #{result['po_id']}",
                f"Delivery date: {result.get('confirmed_date', 'TBD')}\nItems confirmed: {result.get('confirmed_items', 0)}"
            )
        elif result["status"] == "low_confidence":
            await send_slack_notification(
                f"⚠️ Unclear supplier reply for PO #{result['po_id']}",
                f"Confidence: {result.get('confidence', 0):.2f}\nMay need manual review."
            )
            
        return result
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/grn/create")
async def create_grn(data: dict):
    """Create Goods Receipt Note"""
    try:
        po_id = data.get("po_id")
        delivery_date = data.get("delivery_date")
        delivered_items = data.get("delivered_items", [])
        created_by = data.get("created_by", "system")
        
        if not all([po_id, delivery_date, delivered_items]):
            raise HTTPException(status_code=400, detail="po_id, delivery_date, and delivered_items are required")
            
        grn = await supplier_comm_system.create_grn(
            po_id=po_id,
            delivery_date=delivery_date,
            delivered_items=delivered_items,
            created_by=created_by
        )
        
        # Send Slack notification
        await send_slack_notification(
            f"📦 GRN created for PO #{po_id}",
            f"Status: {grn.status}\nVariance: ₹{grn.variance_value:.2f}\nCreated by: {created_by}"
        )
        
        return grn.dict()
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/grn/reconcile")
async def reconcile_grn(data: dict):
    """Reconcile GRN and compute variances"""
    try:
        grn_id = data.get("grn_id")
        if not grn_id:
            raise HTTPException(status_code=400, detail="grn_id is required")
            
        result = await supplier_comm_system.reconcile_grn(grn_id)
        
        # Send Slack notification for significant variances
        if result.get("total_variance", 0) != 0:
            await send_slack_notification(
                f"💰 GRN reconciled with variances",
                f"GRN: {grn_id}\nTotal variance: ₹{result.get('total_variance', 0):.2f}\nStatus: {result.get('status_summary', 'unknown')}"
            )
            
        return result
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/po/{po_id}/thread")
async def get_po_communication_thread(po_id: str):
    """Get complete communication thread for PO"""
    try:
        thread = supplier_comm_system.get_po_thread(po_id)
        return thread
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/grn/{grn_id}")
async def get_grn(grn_id: str):
    """Get GRN by ID"""
    try:
        grn = supplier_comm_system.grn_records.get(grn_id)
        if not grn:
            raise HTTPException(status_code=404, detail="GRN not found")
        return grn.dict()
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# Slack Integration Helper
async def send_slack_notification(title: str, message: str):
    """Send notification to Slack"""
    # Mock Slack notification - in production, use actual Slack API
    print(f"💬 Slack: {title}")
    print(f"   {message}")
    
    # Real implementation:
    # slack_payload = {
    #     "text": title,
    #     "attachments": [{
    #         "color": "#36a64f",
    #         "text": message
    #     }]
    # }
    # async with httpx.AsyncClient() as client:
    #     await client.post(SLACK_WEBHOOK_URL, json=slack_payload)

# Delivery Reminder System
@app.post("/api/delivery/remind")
async def send_delivery_reminders():
    """Send delivery reminders for today's expected deliveries"""
    try:
        today = datetime.now().strftime('%Y-%m-%d')
        
        # Find POs with delivery today
        pending_deliveries = []
        for conf in supplier_comm_system.po_confirmations.values():
            if conf.confirmed_date == today:
                pending_deliveries.append(conf.po_id)
                
        for po_id in pending_deliveries:
            await send_slack_notification(
                f"🚚 Delivery due today: PO #{po_id}",
                f"Expected delivery today. Ready to create GRN?\nUse: POST /api/grn/create"
            )
            
        return {"status": "reminders_sent", "count": len(pending_deliveries)}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
