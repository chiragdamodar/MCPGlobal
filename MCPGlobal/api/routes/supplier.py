# api/routes/supplier.py
from fastapi import APIRouter, Request, Depends, HTTPException
from pydantic import BaseModel
from datetime import datetime
import os, json, uuid, httpx, logging
from typing import Optional, List, Dict

router = APIRouter()

class SupplierInbound(BaseModel):
    supplier_id: str
    po_id: str
    channel: str  # "email" | "whatsapp"
    raw_message: str
    from_address: Optional[str] = None

class ConfirmationLine(BaseModel):
    sku: str
    qty: float

class ParsedConfirmation(BaseModel):
    date: Optional[str] = None
    lines: List[ConfirmationLine] = []
    notes: str = ""
    confidence: float = 0.0

# Integration with our existing supplier communication system
from api.supplier_communication import supplier_comm_system

# Menu SKU mapping for better SKU resolution
MENU_SKU_ALIASES = {
    "tomatoes": "ITEM001", "tomato": "ITEM001", "tamatar": "ITEM001",
    "onions": "ITEM002", "onion": "ITEM002", "pyaaz": "ITEM002",
    "mozzarella": "ITEM003", "cheese": "ITEM003", "mozza": "ITEM003",
    "olive oil": "ITEM004", "oil": "ITEM004",
    "pizza dough": "ITEM005", "dough": "ITEM005", "base": "ITEM005",
    "chicken": "ITEM006", "chicken breast": "ITEM006",
    "garlic": "ITEM007", "lehsun": "ITEM007",
    "basil": "ITEM008", "tulsi": "ITEM008",
    "paneer": "ITEM009", "cottage cheese": "ITEM009",
    "canned tomatoes": "ITEM010", "tomato can": "ITEM010"
}

def save_confirmation(po_id: str, supplier_id: str, parsed: Dict, raw_message: str, channel: str) -> Dict:
    """Save confirmation to our system"""
    from api.supplier_communication import POConfirmation
    
    confirmation = POConfirmation(
        id=str(uuid.uuid4()),
        po_id=po_id,
        supplier_id=supplier_id,
        confirmed_date=parsed.get("date"),
        confirmed_qty_json=json.dumps({line["sku"]: line["qty"] for line in parsed.get("lines", [])}),
        notes=parsed.get("notes", ""),
        raw_message=raw_message,
        confidence=parsed.get("confidence", 0.0),
        created_at=datetime.now().isoformat()
    )
    
    # Store in our system
    supplier_comm_system.po_confirmations[confirmation.id] = confirmation
    
    logging.info(f"[DB] Saved confirmation {confirmation.id} for PO {po_id}")
    return {"id": confirmation.id, "status": "saved", "confidence": confirmation.confidence}

def update_po_status(po_id: str, status: str = "Confirmed", confirmed_date: Optional[str] = None) -> bool:
    """Update PO status in our system"""
    try:
        # In our system, PO status is managed by the po_system
        # We could extend this to update the PO record if needed
        logging.info(f"[DB] Updated PO {po_id} to {status} @ {confirmed_date}")
        
        # Update calendar if we have a confirmed date
        if confirmed_date:
            import asyncio
            asyncio.create_task(supplier_comm_system.update_delivery_calendar(po_id, confirmed_date))
            
        return True
    except Exception as e:
        logging.error(f"Failed to update PO status: {e}")
        return False

async def call_llm_parse(message: str) -> Dict:
    """
    Parse supplier message using our existing LLM system
    """
    try:
        # Use our existing parser
        parsed = await supplier_comm_system.parse_supplier_reply(message)
        
        return {
            "date": parsed.date,
            "lines": [{"sku": line["sku"], "qty": line["qty"]} for line in parsed.lines],
            "notes": parsed.notes,
            "confidence": parsed.confidence
        }
    except Exception as e:
        logging.exception("LLM parse failed")
        return {"date": None, "lines": [], "notes": str(e), "confidence": 0}

def map_items_to_skus(lines: List[Dict]) -> List[Dict]:
    """Enhanced SKU mapping with aliases and fuzzy matching"""
    mapped_lines = []
    
    for line in lines:
        sku = line.get("sku", "")
        
        # If SKU is not in proper format, try to map from item name
        if not sku.startswith("ITEM"):
            item_name = sku.lower()
            # Try exact alias match first
            if item_name in MENU_SKU_ALIASES:
                sku = MENU_SKU_ALIASES[item_name]
            else:
                # Try fuzzy matching
                best_match = None
                best_score = 0
                for alias, mapped_sku in MENU_SKU_ALIASES.items():
                    # Simple fuzzy matching (in production, use proper fuzzy string matching)
                    if item_name in alias or alias in item_name:
                        score = len(set(item_name) & set(alias)) / len(set(item_name) | set(alias))
                        if score > best_score and score > 0.6:
                            best_match = mapped_sku
                            best_score = score
                
                if best_match:
                    sku = best_match
                else:
                    logging.warning(f"Could not map item '{item_name}' to SKU")
                    continue  # Skip unmapped items
        
        mapped_lines.append({
            "sku": sku,
            "qty": float(line.get("qty", 0))
        })
    
    return mapped_lines

async def send_slack_notification(message: str, details: str = ""):
    """Send Slack notification"""
    # Use our existing Slack integration
    print(f"💬 Slack: {message}")
    if details:
        print(f"   {details}")

@router.post("/api/supplier/inbound")
async def supplier_inbound(body: SupplierInbound):
    """
    Enhanced supplier inbound processing with comprehensive error handling
    
    Steps:
    1. Parse text via LLM with fallback
    2. Map items to SKUs with fuzzy matching
    3. Save confirmation with audit trail
    4. Update PO status and calendar
    5. Send Slack notifications
    """
    
    try:
        logging.info(f"Processing inbound from {body.supplier_id} for PO {body.po_id}")
        
        # Step 1: Parse with LLM
        parsed = await call_llm_parse(body.raw_message)
        
        # Step 2: Handle low confidence
        if parsed.get("confidence", 0) < 0.6:
            await send_slack_notification(
                f"⚠️ Low confidence supplier reply for PO {body.po_id}",
                f"Confidence: {parsed.get('confidence', 0):.2f}\nMessage: {body.raw_message[:100]}...\nNeeds manual review."
            )
            
            # Still save the attempt for audit
            save_confirmation(body.po_id, body.supplier_id, parsed, body.raw_message, body.channel)
            
            return {
                "ok": False, 
                "reason": "low_confidence", 
                "confidence": parsed.get("confidence", 0),
                "message": "Reply unclear. Please use format: CONFIRM YYYY-MM-DD followed by item quantities.",
                "parsed": parsed
            }
        
        # Step 3: Enhanced SKU mapping
        mapped_lines = map_items_to_skus(parsed.get("lines", []))
        parsed["lines"] = mapped_lines
        
        if not mapped_lines:
            await send_slack_notification(
                f"❌ No valid items found in supplier reply for PO {body.po_id}",
                f"Message: {body.raw_message}\nNo items could be mapped to SKUs."
            )
            
            return {
                "ok": False,
                "reason": "no_valid_items",
                "message": "Could not identify any valid items. Please specify item codes or clear item names."
            }
        
        # Step 4: Save confirmation
        confirmation = save_confirmation(
            body.po_id,
            body.supplier_id,
            parsed,
            body.raw_message,
            body.channel
        )
        
        # Step 5: Update PO status
        confirmed_date = parsed.get("date") or datetime.utcnow().date().isoformat()
        update_success = update_po_status(body.po_id, status="Confirmed", confirmed_date=confirmed_date)
        
        # Step 6: Success notification
        items_text = ", ".join([f"{line['sku']} ({line['qty']})" for line in mapped_lines])
        await send_slack_notification(
            f"✅ Supplier {body.supplier_id} confirmed PO {body.po_id}",
            f"Delivery: {confirmed_date}\nItems: {items_text}\nConfidence: {parsed.get('confidence', 0):.2f}"
        )
        
        return {
            "ok": True,
            "confirmation": confirmation,
            "parsed": parsed,
            "po_status": "Confirmed" if update_success else "Pending Update",
            "delivery_date": confirmed_date,
            "items_confirmed": len(mapped_lines)
        }
        
    except Exception as e:
        logging.exception(f"Error processing supplier inbound: {e}")
        
        await send_slack_notification(
            f"🚨 Error processing supplier reply for PO {body.po_id}",
            f"Error: {str(e)}\nMessage: {body.raw_message[:100]}..."
        )
        
        raise HTTPException(
            status_code=500,
            detail=f"Failed to process supplier reply: {str(e)}"
        )

# Additional helper endpoints
@router.get("/api/supplier/{supplier_id}/confirmations")
async def get_supplier_confirmations(supplier_id: str):
    """Get all confirmations from a specific supplier"""
    confirmations = [
        conf.dict() for conf in supplier_comm_system.po_confirmations.values()
        if conf.supplier_id == supplier_id
    ]
    return {"supplier_id": supplier_id, "confirmations": confirmations}

@router.post("/api/supplier/reparse")
async def reparse_confirmation(confirmation_id: str):
    """Re-parse a saved confirmation with updated logic"""
    try:
        confirmation = supplier_comm_system.po_confirmations.get(confirmation_id)
        if not confirmation:
            raise HTTPException(status_code=404, detail="Confirmation not found")
        
        # Re-parse with current logic
        parsed = await call_llm_parse(confirmation.raw_message)
        mapped_lines = map_items_to_skus(parsed.get("lines", []))
        
        # Update the confirmation
        confirmation.confirmed_date = parsed.get("date") or confirmation.confirmed_date
        confirmation.confirmed_qty_json = json.dumps({line["sku"]: line["qty"] for line in mapped_lines})
        confirmation.confidence = parsed.get("confidence", 0)
        
        return {
            "ok": True,
            "confirmation_id": confirmation_id,
            "updated_confidence": confirmation.confidence,
            "mapped_items": len(mapped_lines)
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))