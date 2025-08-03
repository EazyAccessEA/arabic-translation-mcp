"""
Translation Service Notifications - Handles MCP Core communications
"""

import httpx
import logging
from datetime import datetime
from typing import Dict, Any

from mcp_core.schemas.context_packet import ContextPacket
from .models import TranslationResult

logger = logging.getLogger(__name__)


class NotificationService:
    """Handles notifications to MCP Core and other services"""
    
    @staticmethod
    async def send_learning_data(original_text: str, translated_text: str, method: str, confidence: float):
        """Send learning data to MCP Core for analysis"""
        try:
            learning_data = {
                "original_text": original_text,
                "translated_text": translated_text,
                "method": method,
                "confidence": confidence,
                "timestamp": datetime.now().isoformat(),
                "event_type": "translation_learning"
            }
            
            context_packet = ContextPacket(
                context_id=f"learning_{datetime.now().timestamp()}",
                source_service="translation",
                target_service="mcp_core",
                data=learning_data,
                timestamp=datetime.now()
            )
            
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    "http://localhost:8000/learning",
                    json=context_packet.dict(),
                    timeout=30.0
                )
                
                if response.status_code == 200:
                    logger.info("Learning data sent to MCP Core")
                    return True
                else:
                    logger.warning(f"Failed to send learning data: {response.status_code}")
                    return False
                    
        except Exception as e:
            logger.error(f"Error sending learning data: {str(e)}")
            return False
    
    @staticmethod
    async def send_live_update_notification(translation_id: str, method: str, confidence: float, 
                                          processing_time: float, glossary_terms_used: int):
        """Send live update notification to MCP Core"""
        try:
            update_data = {
                "translation_id": translation_id,
                "method": method,
                "confidence": confidence,
                "processing_time": processing_time,
                "glossary_terms_used": glossary_terms_used,
                "timestamp": datetime.now().isoformat(),
                "event_type": "translation_update"
            }
            
            context_packet = ContextPacket(
                context_id=translation_id,
                source_service="translation",
                target_service="mcp_core",
                data=update_data,
                timestamp=datetime.now()
            )
            
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    "http://localhost:8000/live-update",
                    json=context_packet.dict(),
                    timeout=30.0
                )
                
                if response.status_code == 200:
                    logger.info(f"Live update sent for translation {translation_id}")
                    return True
                else:
                    logger.warning(f"Failed to send live update: {response.status_code}")
                    return False
                    
        except Exception as e:
            logger.error(f"Error sending live update: {str(e)}")
            return False
    
    @staticmethod
    async def notify_mcp_core(translation_id: str, result: TranslationResult):
        """Notify MCP Core about completed translation"""
        try:
            notification_data = {
                "translation_id": translation_id,
                "result": result.dict(),
                "event_type": "translation_completed",
                "timestamp": datetime.now().isoformat()
            }
            
            context_packet = ContextPacket(
                context_id=translation_id,
                source_service="translation",
                target_service="mcp_core",
                data=notification_data,
                timestamp=datetime.now()
            )
            
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    "http://localhost:8000/context",
                    json=context_packet.dict(),
                    timeout=30.0
                )
                
                if response.status_code == 200:
                    logger.info(f"Notified MCP Core about translation {translation_id}")
                    return True
                else:
                    logger.warning(f"Failed to notify MCP Core: {response.status_code}")
                    return False
                    
        except Exception as e:
            logger.error(f"Error notifying MCP Core: {str(e)}")
            return False 