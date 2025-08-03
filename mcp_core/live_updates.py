"""
Live UI Updates System for MCP Translation Pipeline
Provides real-time updates via Server-Sent Events and WebSockets
"""

import json
import asyncio
import logging
from typing import Dict, List, Any, Set
from datetime import datetime
from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from collections import deque, defaultdict
import threading

logger = logging.getLogger(__name__)

class LiveUpdateManager:
    """Manages live updates for the MCP translation dashboard"""
    
    def __init__(self):
        self.active_connections: Set[asyncio.Queue] = set()
        self.translation_events = deque(maxlen=100)  # Keep last 100 events
        self.glossary_events = deque(maxlen=50)      # Keep last 50 glossary events
        self.system_stats = {
            "total_translations": 0,
            "active_services": 0,
            "glossary_terms": 0,
            "memory_entries": 0,
            "learning_discoveries": 0,
            "last_updated": datetime.now().isoformat()
        }
        self.service_status = {}
        self._lock = threading.Lock()
    
    async def add_connection(self):
        """Add a new SSE connection"""
        queue = asyncio.Queue()
        self.active_connections.add(queue)
        logger.info(f"New live update connection added. Total: {len(self.active_connections)}")
        return queue
    
    async def remove_connection(self, queue):
        """Remove an SSE connection"""
        self.active_connections.discard(queue)
        logger.info(f"Live update connection removed. Total: {len(self.active_connections)}")
    
    async def broadcast_event(self, event_type: str, data: Dict[str, Any]):
        """Broadcast event to all connected clients"""
        if not self.active_connections:
            return
        
        event = {
            "type": event_type,
            "timestamp": datetime.now().isoformat(),
            "data": data
        }
        
        # Store event in appropriate queue
        if event_type.startswith("translation_"):
            self.translation_events.append(event)
        elif event_type.startswith("glossary_"):
            self.glossary_events.append(event)
        
        # Broadcast to all connections
        dead_connections = set()
        for queue in self.active_connections:
            try:
                await queue.put(event)
            except Exception as e:
                logger.warning(f"Failed to send event to connection: {e}")
                dead_connections.add(queue)
        
        # Clean up dead connections
        for dead_queue in dead_connections:
            self.active_connections.discard(dead_queue)
    
    async def translation_started(self, context_id: str, original_text: str, service: str):
        """Notify that a translation has started"""
        await self.broadcast_event("translation_started", {
            "context_id": context_id,
            "original_text": original_text[:100] + "..." if len(original_text) > 100 else original_text,
            "service": service,
            "status": "processing"
        })
        self.system_stats["total_translations"] += 1
        await self._update_system_stats()
    
    async def translation_completed(self, context_id: str, method: str, confidence: float, 
                                  processing_time: float, glossary_terms_used: int):
        """Notify that a translation has completed"""
        await self.broadcast_event("translation_completed", {
            "context_id": context_id,
            "method": method,
            "confidence": confidence,
            "processing_time": processing_time,
            "glossary_terms_used": glossary_terms_used,
            "status": "completed"
        })
        await self._update_system_stats()
    
    async def translation_failed(self, context_id: str, error: str):
        """Notify that a translation has failed"""
        await self.broadcast_event("translation_failed", {
            "context_id": context_id,
            "error": error,
            "status": "failed"
        })
        await self._update_system_stats()
    
    async def glossary_term_discovered(self, term: str, category: str, frequency: int, priority: float):
        """Notify that a new glossary term has been discovered"""
        await self.broadcast_event("glossary_term_discovered", {
            "term": term,
            "category": category,
            "frequency": frequency,
            "priority": priority,
            "ready_for_review": priority >= 60.0
        })
        self.system_stats["learning_discoveries"] += 1
        await self._update_system_stats()
    
    async def glossary_term_added(self, term: str, translation: str, category: str):
        """Notify that a new term has been added to the glossary"""
        await self.broadcast_event("glossary_term_added", {
            "term": term,
            "translation": translation,
            "category": category
        })
        self.system_stats["glossary_terms"] += 1
        await self._update_system_stats()
    
    async def service_status_changed(self, service: str, status: str, details: Dict[str, Any] = None):
        """Notify that a service status has changed"""
        self.service_status[service] = {
            "status": status,
            "last_updated": datetime.now().isoformat(),
            "details": details or {}
        }
        
        await self.broadcast_event("service_status_changed", {
            "service": service,
            "status": status,
            "details": details
        })
        
        # Update active services count
        active_count = sum(1 for s in self.service_status.values() if s["status"] == "healthy")
        self.system_stats["active_services"] = active_count
        await self._update_system_stats()
    
    async def memory_entry_added(self, entry_id: str, quality_score: float, approved: bool):
        """Notify that a new translation memory entry has been added"""
        await self.broadcast_event("memory_entry_added", {
            "entry_id": entry_id,
            "quality_score": quality_score,
            "approved": approved
        })
        self.system_stats["memory_entries"] += 1
        await self._update_system_stats()
    
    async def _update_system_stats(self):
        """Update and broadcast system statistics"""
        self.system_stats["last_updated"] = datetime.now().isoformat()
        await self.broadcast_event("system_stats_updated", self.system_stats.copy())
    
    def get_recent_events(self, event_type: str = "all", limit: int = 20) -> List[Dict[str, Any]]:
        """Get recent events for initial dashboard load"""
        if event_type == "translation":
            return list(self.translation_events)[-limit:]
        elif event_type == "glossary":
            return list(self.glossary_events)[-limit:]
        else:
            # Combine and sort all events
            all_events = list(self.translation_events) + list(self.glossary_events)
            all_events.sort(key=lambda x: x["timestamp"], reverse=True)
            return all_events[-limit:]
    
    def get_system_status(self) -> Dict[str, Any]:
        """Get complete system status for dashboard"""
        return {
            "stats": self.system_stats,
            "services": self.service_status,
            "active_connections": len(self.active_connections),
            "recent_events": self.get_recent_events(limit=10)
        }

# Global live update manager
live_updates = LiveUpdateManager()

async def generate_sse_stream(queue: asyncio.Queue):
    """Generate Server-Sent Events stream"""
    try:
        while True:
            try:
                # Wait for new event with timeout
                event = await asyncio.wait_for(queue.get(), timeout=30.0)
                
                # Format as SSE
                event_data = json.dumps(event, ensure_ascii=False)
                yield f"data: {event_data}\n\n"
                
            except asyncio.TimeoutError:
                # Send heartbeat to keep connection alive
                heartbeat = {
                    "type": "heartbeat",
                    "timestamp": datetime.now().isoformat()
                }
                yield f"data: {json.dumps(heartbeat)}\n\n"
                
    except Exception as e:
        logger.error(f"SSE stream error: {e}")
    finally:
        await live_updates.remove_connection(queue)

def setup_live_updates(app: FastAPI):
    """Setup live update endpoints on FastAPI app"""
    
    @app.get("/live/events")
    async def live_events():
        """Server-Sent Events endpoint for live updates"""
        queue = await live_updates.add_connection()
        
        # Send initial system status
        initial_status = live_updates.get_system_status()
        await queue.put({
            "type": "initial_status",
            "timestamp": datetime.now().isoformat(),
            "data": initial_status
        })
        
        return StreamingResponse(
            generate_sse_stream(queue),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Headers": "Cache-Control"
            }
        )
    
    @app.get("/live/status")
    async def get_live_status():
        """Get current system status (REST endpoint)"""
        return live_updates.get_system_status()
    
    @app.get("/live/events/recent")
    async def get_recent_events(event_type: str = "all", limit: int = 20):
        """Get recent events (REST endpoint)"""
        return {
            "events": live_updates.get_recent_events(event_type, limit),
            "total_connections": len(live_updates.active_connections)
        }
    
    logger.info("Live update endpoints configured")
    return live_updates