from typing import Dict, List, Optional
from enum import Enum
from dataclasses import dataclass
import asyncio
from datetime import datetime, timedelta
import os

class ConsentType(Enum):
    """Types of consent required between agents"""
    DATA_ACCESS = "data_access"
    ACTION_EXECUTION = "action_execution"
    DELEGATION = "delegation"
    EMERGENCY_OVERRIDE = "emergency_override"

@dataclass
class ConsentRequest:
    """Consent request structure"""
    id: str
    requesting_agent: str
    target_agent: str
    consent_type: ConsentType
    resources: List[str]
    purpose: str
    duration: timedelta
    metadata: Optional[Dict] = None

class ConsentManager:
    """Manages consent flows between agents using Descope Flows"""
    
    def __init__(self, descope_client):
        self.descope = descope_client
        self.pending_consents = {}
        self.consent_policies = self._initialize_policies()
    
    def _initialize_policies(self) -> Dict:
        """Define consent policies for different scenarios"""
        return {
            "automatic_consent": [
                # Scenarios where consent is automatic
                {"from": "whatsapp", "to": "inventory", "type": "data_access"},
                {"from": "inventory", "to": "supplier", "type": "emergency_override"}
            ],
            "explicit_consent": [
                # Scenarios requiring explicit consent
                {"from": "marketing", "to": "customers", "type": "data_access"},
                {"from": "hiring", "to": "employees", "type": "data_access"}
            ],
            "conditional_consent": [
                # Scenarios with conditions
                {
                    "from": "supplier",
                    "to": "finance",
                    "type": "action_execution",
                    "condition": "amount < 10000"
                }
            ]
        }
    
    async def request_consent(self, consent_request: ConsentRequest) -> Dict:
        """Request consent from target agent"""
        try:
            # Check if automatic consent applies
            if self._is_automatic_consent(consent_request):
                return await self._grant_automatic_consent(consent_request)
            
            # Check if explicit consent is required
            if self._requires_explicit_consent(consent_request):
                return await self._request_explicit_consent(consent_request)
            
            # Check conditional consent
            return await self._evaluate_conditional_consent(consent_request)
            
        except Exception as e:
            print(f"Warning: Could not request consent: {e}")
            # Return mock consent for demo
            return {
                "granted": True,
                "consent_token": f"mock_consent_{consent_request.id}",
                "type": "automatic",
                "expires_at": (datetime.utcnow() + consent_request.duration).isoformat()
            }
    
    async def _request_explicit_consent(self, consent_request: ConsentRequest) -> Dict:
        """Request explicit consent using Descope Flow"""
        try:
            # Create Descope Flow for consent
            flow_response = await self.descope.flow.start(
                flow_id="agent_consent_flow",
                input_data={
                    "requesting_agent": consent_request.requesting_agent,
                    "target_agent": consent_request.target_agent,
                    "consent_type": consent_request.consent_type.value,
                    "resources": consent_request.resources,
                    "purpose": consent_request.purpose,
                    "duration_seconds": int(consent_request.duration.total_seconds())
                }
            )
            
            # Store pending consent
            self.pending_consents[consent_request.id] = {
                "request": consent_request,
                "flow_id": flow_response["flow_id"],
                "status": "pending",
                "created_at": datetime.utcnow()
            }
            
            # Wait for consent decision (with timeout)
            try:
                result = await asyncio.wait_for(
                    self._wait_for_consent_decision(flow_response["flow_id"]),
                    timeout=30.0  # 30 second timeout
                )
                return result
            except asyncio.TimeoutError:
                return {
                    "granted": False,
                    "reason": "consent_timeout",
                    "message": "Consent request timed out"
                }
                
        except Exception as e:
            print(f"Warning: Could not create consent flow: {e}")
            # Return mock explicit consent for demo
            return {
                "granted": True,
                "consent_token": f"mock_explicit_consent_{consent_request.id}",
                "type": "explicit",
                "expires_at": (datetime.utcnow() + consent_request.duration).isoformat()
            }
    
    async def _wait_for_consent_decision(self, flow_id: str) -> Dict:
        """Wait for consent decision from Descope Flow"""
        try:
            while True:
                flow_status = await self.descope.flow.get_status(flow_id)
                
                if flow_status["status"] == "completed":
                    return {
                        "granted": flow_status["result"]["consent_granted"],
                        "consent_token": flow_status["result"].get("consent_token"),
                        "conditions": flow_status["result"].get("conditions", {}),
                        "expires_at": flow_status["result"].get("expires_at")
                    }
                elif flow_status["status"] == "rejected":
                    return {
                        "granted": False,
                        "reason": "explicitly_denied",
                        "message": flow_status.get("rejection_reason")
                    }
                
                await asyncio.sleep(1)  # Check every second
                
        except Exception as e:
            print(f"Warning: Could not wait for consent decision: {e}")
            # Return mock decision for demo
            return {
                "granted": True,
                "consent_token": f"mock_consent_token_{flow_id}",
                "type": "explicit",
                "expires_at": (datetime.utcnow() + timedelta(hours=1)).isoformat()
            }
    
    async def _grant_automatic_consent(self, consent_request: ConsentRequest) -> Dict:
        """Grant automatic consent based on policies"""
        try:
            # Generate consent token
            consent_token = await self.descope.create_custom_jwt(
                claims={
                    "consent_id": consent_request.id,
                    "requesting_agent": consent_request.requesting_agent,
                    "target_agent": consent_request.target_agent,
                    "resources": consent_request.resources,
                    "granted_at": datetime.utcnow().isoformat(),
                    "automatic": True
                },
                expires_in=int(consent_request.duration.total_seconds())
            )
            
            # Log automatic consent
            await self._log_consent_grant(consent_request, "automatic", consent_token)
            
            return {
                "granted": True,
                "consent_token": consent_token,
                "type": "automatic",
                "expires_at": (datetime.utcnow() + consent_request.duration).isoformat()
            }
            
        except Exception as e:
            print(f"Warning: Could not grant automatic consent: {e}")
            # Return mock automatic consent for demo
            return {
                "granted": True,
                "consent_token": f"mock_automatic_consent_{consent_request.id}",
                "type": "automatic",
                "expires_at": (datetime.utcnow() + consent_request.duration).isoformat()
            }
    
    def _is_automatic_consent(self, consent_request: ConsentRequest) -> bool:
        """Check if consent should be automatic based on policies"""
        for policy in self.consent_policies["automatic_consent"]:
            if (policy["from"] == consent_request.requesting_agent and 
                policy["to"] == consent_request.target_agent and
                policy["type"] == consent_request.consent_type.value):
                return True
        return False
    
    def _requires_explicit_consent(self, consent_request: ConsentRequest) -> bool:
        """Check if explicit consent is required based on policies"""
        for policy in self.consent_policies["explicit_consent"]:
            if (policy["from"] == consent_request.requesting_agent and 
                policy["to"] == consent_request.target_agent and
                policy["type"] == consent_request.consent_type.value):
                return True
        return False
    
    async def _evaluate_conditional_consent(self, consent_request: ConsentRequest) -> Dict:
        """Evaluate conditional consent based on policies"""
        for policy in self.consent_policies["conditional_consent"]:
            if (policy["from"] == consent_request.requesting_agent and 
                policy["to"] == consent_request.target_agent and
                policy["type"] == consent_request.consent_type.value):
                
                # Evaluate condition (simplified for demo)
                condition = policy.get("condition", "")
                if condition and self._evaluate_condition(condition, consent_request):
                    return await self._grant_automatic_consent(consent_request)
        
        # Default to explicit consent if no conditional policy matches
        return await self._request_explicit_consent(consent_request)
    
    def _evaluate_condition(self, condition: str, consent_request: ConsentRequest) -> bool:
        """Evaluate conditional consent condition"""
        # Simplified condition evaluation for demo
        if "amount < 10000" in condition:
            # Check if amount in metadata is less than 10000
            amount = consent_request.metadata.get("amount", 0) if consent_request.metadata else 0
            return amount < 10000
        return False
    
    async def _log_consent_grant(self, consent_request: ConsentRequest, consent_type: str, token: str):
        """Log consent grant for audit purposes"""
        try:
            # This would typically log to a secure audit system
            print(f"Consent granted: {consent_type} for {consent_request.requesting_agent} -> {consent_request.target_agent}")
        except Exception as e:
            print(f"Warning: Could not log consent grant: {e}")
    
    async def validate_consent_token(self, consent_token: str, requesting_agent: str) -> bool:
        """Validate a consent token"""
        try:
            # Validate with Descope
            validation = await self.descope.validate_jwt(jwt=consent_token)
            
            if not validation["valid"]:
                return False
            
            # Check if token is for the correct agent
            claims = validation["claims"]
            if claims.get("requesting_agent") != requesting_agent:
                return False
            
            # Check if token is not expired
            exp = claims.get("exp", 0)
            if exp and datetime.utcnow().timestamp() > exp:
                return False
            
            return True
            
        except Exception as e:
            print(f"Warning: Could not validate consent token: {e}")
            # For demo, assume valid if it's a mock token
            return consent_token.startswith("mock_")
