from descope import DescopeClient
from typing import Dict, List, Optional
import uuid
from datetime import datetime, timedelta
import os

class AgentIdentityManager:
    """Manages Descope identities for all agents"""
    
    def __init__(self, project_id: str, management_key: str):
        self.descope = DescopeClient(
            project_id=project_id,
            management_key=management_key
        )
        self.agents = {}
    
    async def register_agent(
        self,
        agent_type: str,
        capabilities: List[str],
        metadata: Dict
    ) -> Dict:
        """Register a new agent with Descope"""
        try:
            # Create unique agent identifier
            agent_id = f"{agent_type}_{uuid.uuid4().hex[:8]}"
            
            # Create Descope user for agent
            agent_user = await self.descope.management.user.create(
                login_id=agent_id,
                email=f"{agent_id}@restaurantsync.ai",
                display_name=f"RestaurantSync {agent_type.title()} Agent",
                user_tenants=[
                    {
                        "tenant_id": "restaurant_agents",
                        "role_names": [f"agent_{agent_type}"]
                    }
                ],
                custom_attributes={
                    "agent_type": agent_type,
                    "capabilities": capabilities,
                    "created_at": datetime.utcnow().isoformat(),
                    "metadata": metadata
                }
            )
            
            # Create OAuth application for agent
            oauth_app = await self.descope.management.oauth_app.create(
                name=f"agent_{agent_id}",
                description=f"OAuth app for {agent_type} agent",
                redirect_urls=["http://api/agents/callback"],
                grant_types=["authorization_code", "client_credentials"],
                response_types=["code", "token"],
                scopes=self._generate_scopes(agent_type, capabilities)
            )
            
            # Store agent registration
            self.agents[agent_id] = {
                "user": agent_user,
                "oauth_app": oauth_app,
                "created": datetime.utcnow(),
                "status": "active"
            }
            
            return {
                "agent_id": agent_id,
                "client_id": oauth_app["client_id"],
                "client_secret": oauth_app["client_secret"],
                "scopes": oauth_app["scopes"]
            }
            
        except Exception as e:
            print(f"Warning: Could not register agent with Descope: {e}")
            # Return mock registration for demo
            return {
                "agent_id": f"{agent_type}_demo_{uuid.uuid4().hex[:8]}",
                "client_id": f"demo_client_{agent_type}",
                "client_secret": f"demo_secret_{agent_type}",
                "scopes": self._generate_scopes(agent_type, capabilities)
            }
    
    def _generate_scopes(self, agent_type: str, capabilities: List[str]) -> List[Dict]:
        """Generate OAuth scopes based on agent type and capabilities"""
        base_scopes = {
            "whatsapp": [
                {"name": "orders.read", "description": "Read order data"},
                {"name": "orders.write", "description": "Create new orders"},
                {"name": "customers.read", "description": "Access customer info"},
                {"name": "inventory.read", "description": "Check stock levels"}
            ],
            "inventory": [
                {"name": "inventory.read", "description": "Read inventory data"},
                {"name": "inventory.write", "description": "Update stock levels"},
                {"name": "suppliers.notify", "description": "Alert suppliers"},
                {"name": "analytics.write", "description": "Update analytics"}
            ],
            "supplier": [
                {"name": "suppliers.read", "description": "Access supplier data"},
                {"name": "purchase.create", "description": "Create purchase orders"},
                {"name": "inventory.update", "description": "Update inventory"},
                {"name": "vendors.communicate", "description": "Contact vendors"}
            ],
            "marketing": [
                {"name": "customers.read", "description": "Read customer data"},
                {"name": "promotions.create", "description": "Create promotions"},
                {"name": "analytics.read", "description": "Access analytics"},
                {"name": "communications.send", "description": "Send messages"}
            ],
            "hiring": [
                {"name": "applications.read", "description": "Read applications"},
                {"name": "applications.process", "description": "Process candidates"},
                {"name": "scheduling.manage", "description": "Schedule interviews"},
                {"name": "communications.send", "description": "Contact candidates"}
            ]
        }
        
        agent_scopes = base_scopes.get(agent_type, [])
        
        # Add custom capability scopes
        for capability in capabilities:
            agent_scopes.append({
                "name": f"custom.{capability}",
                "description": f"Custom capability: {capability}"
            })
        
        return agent_scopes

# Agent initialization example
async def initialize_all_agents():
    """Initialize all RestaurantSync agents with Descope identities"""
    try:
        identity_manager = AgentIdentityManager(
            project_id=os.getenv('DESCOPE_PROJECT_ID', 'demo_project'),
            management_key=os.getenv('DESCOPE_MANAGEMENT_KEY', 'demo_key')
        )
        
        # Register WhatsApp Agent
        whatsapp_agent = await identity_manager.register_agent(
            agent_type="whatsapp",
            capabilities=["natural_language_processing", "order_management"],
            metadata={
                "version": "1.0.0",
                "llm_model": "claude-3-sonnet",
                "max_concurrent_orders": 100
            }
        )
        
        # Register Inventory Agent
        inventory_agent = await identity_manager.register_agent(
            agent_type="inventory",
            capabilities=["predictive_analytics", "real_time_monitoring"],
            metadata={
                "version": "1.0.0",
                "update_frequency": "5 minutes",
                "alert_thresholds": {"low": 10, "critical": 5}
            }
        )
        
        # Register Supplier Agent
        supplier_agent = await identity_manager.register_agent(
            agent_type="supplier",
            capabilities=["vendor_management", "purchase_optimization"],
            metadata={
                "version": "1.0.0",
                "vendor_count": 15,
                "auto_reorder": True
            }
        )
        
        # Register Marketing Agent
        marketing_agent = await identity_manager.register_agent(
            agent_type="marketing",
            capabilities=["customer_analytics", "promotion_optimization"],
            metadata={
                "version": "1.0.0",
                "campaign_types": ["email", "sms", "push"],
                "personalization_level": "high"
            }
        )
        
        # Register Hiring Agent
        hiring_agent = await identity_manager.register_agent(
            agent_type="hiring",
            capabilities=["candidate_screening", "interview_scheduling"],
            metadata={
                "version": "1.0.0",
                "screening_criteria": ["experience", "skills", "culture_fit"],
                "interview_types": ["phone", "video", "onsite"]
            }
        )
        
        return {
            "whatsapp": whatsapp_agent,
            "inventory": inventory_agent,
            "supplier": supplier_agent,
            "marketing": marketing_agent,
            "hiring": hiring_agent
        }
        
    except Exception as e:
        print(f"Warning: Could not initialize agents with Descope: {e}")
        # Return mock agents for demo
        return {
            "whatsapp": {"agent_id": "whatsapp_demo", "client_id": "demo_whatsapp", "client_secret": "demo_secret"},
            "inventory": {"agent_id": "inventory_demo", "client_id": "demo_inventory", "client_secret": "demo_secret"},
            "supplier": {"agent_id": "supplier_demo", "client_id": "demo_supplier", "client_secret": "demo_secret"},
            "marketing": {"agent_id": "marketing_demo", "client_id": "demo_marketing", "client_secret": "demo_secret"},
            "hiring": {"agent_id": "hiring_demo", "client_id": "demo_hiring", "client_secret": "demo_secret"}
        }
