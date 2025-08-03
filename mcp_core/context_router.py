"""
Context router for handling routing between MCP nodes
"""

import asyncio
import httpx
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
import uuid

from .schemas.context_packet import ContextPacket, ServiceStatus
from .logging_config import setup_logging


logger = setup_logging("context_router")


class ContextRouter:
    """Router for managing context packets between services"""
    
    def __init__(self):
        self.contexts: Dict[str, ContextPacket] = {}
        self.service_endpoints = {
            "ingestion": "http://localhost:8001",
            "ocr": "http://localhost:8002",
            "translation": "http://localhost:8004",
            "layout": "http://localhost:8005",
            "review": "http://localhost:8006",
            "glossary": "http://localhost:8007"
        }
        self.client = httpx.AsyncClient(timeout=30.0)
    
    async def create_context(self, service: str, data: Dict[str, Any], parent_id: Optional[str] = None) -> ContextPacket:
        """Create a new context packet"""
        context_id = str(uuid.uuid4())
        
        context = ContextPacket(
            id=context_id,
            service=service,
            status=ServiceStatus.PENDING,
            data=data,
            parent_context=parent_id,
            timestamp=datetime.now()
        )
        
        self.contexts[context_id] = context
        logger.info(f"Created context {context_id} for service {service}")
        
        return context
    
    async def route_to_service(self, context: ContextPacket) -> bool:
        """Route context packet to appropriate service"""
        try:
            service_url = self.service_endpoints.get(context.service)
            if not service_url:
                logger.error(f"Unknown service: {context.service}")
                return False
            
            # Update context status
            context.status = ServiceStatus.PROCESSING
            context.timestamp = datetime.now()
            
            # Send to service
            async with httpx.AsyncClient(timeout=30.0) as client:
                # Serialize context with proper datetime handling
                context_dict = context.model_dump()
                if 'timestamp' in context_dict and isinstance(context_dict['timestamp'], datetime):
                    context_dict['timestamp'] = context_dict['timestamp'].isoformat()
                
                response = await client.post(
                    f"{service_url}/process",
                    json=context_dict
                )
                
                if response.status_code == 200:
                    result = response.json()
                    context.data.update(result.get("data", {}))
                    context.status = ServiceStatus.COMPLETED
                    logger.info(f"Successfully routed context {context.id} to {context.service}")
                    return True
                else:
                    context.status = ServiceStatus.FAILED
                    logger.error(f"Service {context.service} returned {response.status_code}")
                    return False
                    
        except Exception as e:
            context.status = ServiceStatus.FAILED
            logger.error(f"Error routing context {context.id}: {str(e)}")
            return False
    
    async def get_context(self, context_id: str) -> Optional[ContextPacket]:
        """Get context by ID"""
        return self.contexts.get(context_id)
    
    async def update_context(self, context_id: str, **kwargs) -> Optional[ContextPacket]:
        """Update context with new data"""
        context = self.contexts.get(context_id)
        if not context:
            return None
        
        for key, value in kwargs.items():
            if hasattr(context, key):
                setattr(context, key, value)
        
        context.timestamp = datetime.now()
        logger.info(f"Updated context {context_id}")
        return context
    
    async def list_contexts(self, service: Optional[str] = None) -> List[ContextPacket]:
        """List all contexts, optionally filtered by service"""
        contexts = list(self.contexts.values())
        if service:
            contexts = [c for c in contexts if c.service == service]
        return contexts
    
    async def cleanup_old_contexts(self, max_age_hours: int = 24):
        """Clean up old contexts"""
        cutoff = datetime.now() - timedelta(hours=max_age_hours)
        old_contexts = [
            context_id for context_id, context in self.contexts.items()
            if context.timestamp < cutoff
        ]
        
        for context_id in old_contexts:
            del self.contexts[context_id]
        
        if old_contexts:
            logger.info(f"Cleaned up {len(old_contexts)} old contexts")


# Global router instance
context_router = ContextRouter() 