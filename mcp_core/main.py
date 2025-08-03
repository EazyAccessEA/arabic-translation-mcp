"""
MCP Core - Central command system for Arabic translation services
"""

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Dict, List, Optional, Any
import uvicorn
from datetime import datetime

from mcp_core.logging_config import setup_logging
from mcp_core.context_router import context_router
from mcp_core.schemas.context_packet import ContextPacket, ServiceStatus
from mcp_core.live_updates import setup_live_updates, live_updates
from mcp_core.service_registry import service_registry
from mcp_core.load_balancer import load_balancer
from mcp_core.metrics import metrics_collector, MetricsMiddleware


# Setup logging
logger = setup_logging("mcp_core")

# Create FastAPI app
app = FastAPI(
    title="MCP Core - Arabic Translation System",
    version="2.0.0",
    description="Central command system for Arabic translation services",
    docs_url="/docs",
    redoc_url="/redoc"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Setup live updates system
setup_live_updates(app)

# Setup metrics middleware
metrics_middleware = MetricsMiddleware(metrics_collector)
app.middleware("http")(metrics_middleware)

# Initialize service registry and load balancer
@app.on_event("startup")
async def startup_event():
    """Initialize MCP Core components on startup"""
    try:
        # Start service registry
        await service_registry.start()
        
        # Register services with load balancer
        for service_name, service_info in service_registry.services.items():
            load_balancer.register_service(service_info)
        
        # Update metrics
        metrics_collector.set_gauge("mcp_core_services_total", len(service_registry.services))
        
        logger.info("✅ MCP Core components initialized")
        
    except Exception as e:
        logger.error(f"❌ Failed to initialize MCP Core components: {e}")

@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup MCP Core components on shutdown"""
    try:
        await service_registry.stop()
        logger.info("🛑 MCP Core components stopped")
    except Exception as e:
        logger.error(f"❌ Error during shutdown: {e}")


class CreateContextRequest(BaseModel):
    """Request model for creating a new context"""
    service: str
    data: Dict[str, Any]
    parent_id: Optional[str] = None


@app.get("/")
async def root():
    """Root endpoint with system overview"""
    contexts = await context_router.list_contexts()
    stats = {
        "total_contexts": len(contexts),
        "services": ["ingestion", "ocr", "translation"],
        "status": "healthy"
    }
    
    return {
        "message": "MCP Core - Arabic Translation System",
        "version": "2.0.0",
        "stats": stats,
        "timestamp": datetime.now().isoformat()
    }


@app.post("/context")
async def create_context(request: CreateContextRequest):
    """Create a new context packet"""
    try:
        context = await context_router.create_context(
            service=request.service,
            data=request.data,
            parent_id=request.parent_id
        )
        
        return {
            "status": "created",
            "context_id": context.id,
            "service": context.service,
            "timestamp": context.timestamp.isoformat()
        }
    except Exception as e:
        logger.error(f"Error creating context: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/context/{context_id}")
async def get_context(context_id: str):
    """Get a specific context by ID"""
    context = await context_router.get_context(context_id)
    if not context:
        raise HTTPException(status_code=404, detail="Context not found")
    return context


@app.put("/context/{context_id}")
async def update_context(context_id: str, updates: Dict[str, Any]):
    """Update an existing context"""
    context = await context_router.update_context(context_id, **updates)
    if not context:
        raise HTTPException(status_code=404, detail="Context not found")
    return {"status": "updated", "context_id": context_id}


@app.delete("/context/{context_id}")
async def delete_context(context_id: str):
    """Delete a context"""
    context = await context_router.get_context(context_id)
    if not context:
        raise HTTPException(status_code=404, detail="Context not found")
    
    # Remove from router
    if context_id in context_router.contexts:
        del context_router.contexts[context_id]
    
    return {"status": "deleted", "context_id": context_id}


@app.get("/contexts")
async def list_contexts(service: Optional[str] = None):
    """List all contexts, optionally filtered by service"""
    contexts = await context_router.list_contexts(service)
    return {
        "contexts": contexts,
        "total": len(contexts),
        "service_filter": service
    }


@app.post("/route/{context_id}")
async def route_context(context_id: str):
    """Route a context to its appropriate service"""
    context = await context_router.get_context(context_id)
    if not context:
        raise HTTPException(status_code=404, detail="Context not found")
    
    success = await context_router.route_to_service(context)
    
    if success:
        return {"status": "routed", "context_id": context_id, "service": context.service}
    else:
        raise HTTPException(status_code=500, detail="Failed to route context")


@app.get("/stats")
async def get_stats():
    """Get comprehensive system statistics"""
    contexts = await context_router.list_contexts()
    total_contexts = len(contexts)
    
    # Calculate stats by service
    service_stats = {}
    for context in contexts:
        service = context.service
        if service not in service_stats:
            service_stats[service] = {"total": 0, "completed": 0, "failed": 0, "pending": 0}
        
        service_stats[service]["total"] += 1
        if context.status == ServiceStatus.COMPLETED:
            service_stats[service]["completed"] += 1
        elif context.status == ServiceStatus.FAILED:
            service_stats[service]["failed"] += 1
        elif context.status == ServiceStatus.PENDING:
            service_stats[service]["pending"] += 1
    
    # Get service registry stats
    service_registry_stats = await service_registry.get_service_stats()
    
    # Get load balancer stats
    lb_stats = load_balancer.get_load_balancer_stats()
    
    # Get metrics
    metrics = metrics_collector.get_all_metrics()
    
    # Update metrics
    metrics_collector.set_gauge("mcp_core_contexts_active", total_contexts)
    metrics_collector.set_gauge("mcp_core_services_online", service_registry_stats.get("online_services", 0))
    
    return {
        "contexts": {
            "total": total_contexts,
            "service_stats": service_stats,
            "active_services": list(service_stats.keys())
        },
        "services": service_registry_stats,
        "load_balancer": lb_stats,
        "metrics": metrics,
        "timestamp": datetime.now().isoformat()
    }


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    contexts = await context_router.list_contexts()
    return {
        "status": "healthy",
        "service": "mcp_core",
        "version": "2.0.0",
        "contexts_count": len(contexts),
        "timestamp": datetime.now().isoformat()
    }


@app.post("/cleanup")
async def cleanup_contexts(background_tasks: BackgroundTasks):
    """Clean up old contexts"""
    background_tasks.add_task(context_router.cleanup_old_contexts)
    return {"status": "cleanup_scheduled", "message": "Old contexts will be cleaned up"}


@app.get("/metrics")
async def get_metrics():
    """Get all metrics in Prometheus format"""
    return metrics_collector.export_prometheus_format()

@app.get("/metrics/json")
async def get_metrics_json():
    """Get all metrics in JSON format"""
    return metrics_collector.get_all_metrics()

@app.get("/health/detailed")
async def get_detailed_health():
    """Get detailed system health information"""
    health_data = metrics_collector.get_system_health()
    service_stats = await service_registry.get_service_stats()
    
    return {
        "system_health": health_data,
        "service_registry": service_stats,
        "load_balancer": load_balancer.get_load_balancer_stats(),
        "timestamp": datetime.now().isoformat()
    }

@app.get("/services")
async def get_services():
    """Get all registered services"""
    services = []
    for name, service_info in service_registry.services.items():
        services.append({
            "name": name,
            "endpoint": service_info.endpoint,
            "status": service_info.status.value,
            "health_score": service_info.health_score,
            "capabilities": service_info.capabilities,
            "last_seen": service_info.last_seen.isoformat(),
            "response_time": service_info.response_time
        })
    
    return {
        "services": services,
        "total": len(services),
        "online": len([s for s in services if s["status"] == "online"]),
        "timestamp": datetime.now().isoformat()
    }

@app.post("/live/notify")
async def receive_live_notification(notification: Dict[str, Any]):
    """Receive live notifications from services and broadcast to UI"""
    try:
        event_type = notification.get("event_type", "unknown")
        data = notification.get("data", {})
        
        # Broadcast the event to all connected clients
        if event_type == "translation_completed":
            await live_updates.translation_completed(
                context_id=data.get("context_id", ""),
                method=data.get("method", "unknown"),
                confidence=data.get("confidence", 0.0),
                processing_time=data.get("processing_time", 0.0),
                glossary_terms_used=data.get("glossary_terms_used", 0)
            )
        elif event_type == "translation_started":
            await live_updates.translation_started(
                context_id=data.get("context_id", ""),
                original_text=data.get("original_text", ""),
                service=data.get("service", "unknown")
            )
        elif event_type == "glossary_term_discovered":
            await live_updates.glossary_term_discovered(
                term=data.get("term", ""),
                category=data.get("category", ""),
                frequency=data.get("frequency", 0),
                priority=data.get("priority", 0.0)
            )
        elif event_type == "service_status_changed":
            await live_updates.service_status_changed(
                service=data.get("service", ""),
                status=data.get("status", "unknown"),
                details=data.get("details", {})
            )
        
        return {"status": "notification_received", "event_type": event_type}
        
    except Exception as e:
        logger.error(f"Error processing live notification: {e}")
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    logger.info("🚀 Starting MCP Core...")
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8000,
        log_level="info",
        access_log=True
    ) 