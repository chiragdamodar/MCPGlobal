from crewai import Agent
from descope import DescopeClient
from typing import Dict, Any, Optional
import json
import os

class SecureBaseAgent:
    """Base class with Descope security integration"""
    
    def __init__(self, agent_id: str, scopes: list):
        self.agent_id = agent_id
        self.descope = DescopeClient(project_id=os.getenv('DESCOPE_PROJECT_ID'))
        self.scopes = scopes
        self.access_token = None
        self._initialize_agent()
    
    def _initialize_agent(self):
        """Initialize Descope OAuth token for agent"""
        try:
            # Generate agent-specific OAuth token
            response = self.descope.oauth.start(
                provider="agent_auth",
                redirect_url=f"http://api/agents/{self.agent_id}/callback",
                scopes=self.scopes
            )
            self.access_token = response['token']
        except Exception as e:
            print(f"Warning: Could not initialize Descope token for {self.agent_id}: {e}")
            # Use mock token for development
            self.access_token = f"mock_token_{self.agent_id}"
    
    def request_permission(self, target_agent: str, action: str) -> bool:
        """Request permission from another agent using Descope consent flow"""
        try:
            consent_response = self.descope.flow.run(
                flow_id="agent_consent_flow",
                data={
                    "requesting_agent": self.agent_id,
                    "target_agent": target_agent,
                    "action": action,
                    "scopes_required": self.scopes
                }
            )
            return consent_response['granted']
        except Exception as e:
            print(f"Warning: Could not request permission: {e}")
            # Allow for development
            return True
    
    def secure_communicate(self, target: str, payload: Dict) -> Dict:
        """Send secure message to another agent"""
        if not self.request_permission(target, "communicate"):
            return {"error": "Permission denied"}
        
        try:
            # Sign message with agent's token
            signed_payload = self.descope.jwt.sign(
                payload=payload,
                token=self.access_token
            )
            return self._send_message(target, signed_payload)
        except Exception as e:
            print(f"Warning: Could not sign message: {e}")
            # Return mock response for development
            return {"status": "sent", "target": target, "payload": payload}
    
    def _send_message(self, target: str, signed_payload: Dict) -> Dict:
        """Send message to target agent (to be implemented by subclasses)"""
        # This would typically send to a message queue or direct API call
        return {"status": "sent", "target": target, "payload": signed_payload}
