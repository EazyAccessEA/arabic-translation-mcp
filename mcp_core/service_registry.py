"""
Service Registry - Dynamic service discovery and health monitoring
Handles service registration, health checks, and load balancing
"""

import asyncio
import httpx
from typing import Dict, List, Optional, Any, Set
from datetime import datetime, timedelta
from dataclasses import dataclass
from enum import Enum
import logging

from .logging_config import setup_logging

logger = setup_logging("service_registry")


class ServiceStatus(str, Enum):
    ONLINE = "online"
    OFFLINE = "offline"
    DEGRADED = "degraded"
    UNKNOWN = "unknown"


@dataclass
class ServiceInfo:
    """Information about a registered service"""
    name: str
    endpoint: str
    port: int
    status: ServiceStatus
    last_seen: datetime
    health_score: float
    capabilities: List[str]
    metadata: Dict[str, Any]
    load: float = 0.0
    response_time: float = 0.0


class ServiceRegistry:
    """Dynamic service registry with health monitoring"""
    
    def __init__(self):
        self.services: Dict[str, ServiceInfo] = {}
        self.health_check_interval = 30  # seconds
        self.service_timeout = 10  # seconds
        self.health_check_task: Optional[asyncio.Task] = None
        
        # Default service configurations
        self.default_services = {
            "ingestion": {
                "endpoint": "http://localhost:8001",
                "port": 8001,
                "capabilities": ["file_processing", "metadata_extraction", "ocr_routing"],
                "health_endpoint": "/health"
            },
            "ocr": {
                "endpoint": "http://localhost:8002",
                "port": 8002,
                "capabilities": ["text_extraction", "arabic_ocr", "image_processing"],
                "health_endpoint": "/health"
            },
            "translation": {
                "endpoint": "http://localhost:8004",
                "port": 8004,
                "capabilities": ["arabic_translation", "glossary_lookup", "batch_processing"],
                "health_endpoint": "/health"
            },
            "review": {
                "endpoint": "http://localhost:8005",
                "port": 8005,
                "capabilities": ["quality_assessment", "scholar_approval", "translation_memory"],
                "health_endpoint": "/health"
            },
            "layout": {
                "endpoint": "http://localhost:8006",
                "port": 8006,
                "capabilities": ["document_layout", "formatting", "structure_analysis"],
                "health_endpoint": "/health"
            }
        }
    
    async def start(self):
        """Start the service registry and health monitoring"""
        logger.info("🚀 Starting Service Registry...")
        
        # Register default services
        for service_name, config in self.default_services.items():
            await self.register_service(
                name=service_name,
                endpoint=config["endpoint"],
                port=config["port"],
                capabilities=config["capabilities"]
            )
        
        # Start health monitoring
        self.health_check_task = asyncio.create_task(self._health_monitor_loop())
        logger.info("✅ Service Registry started")
    
    async def stop(self):
        """Stop the service registry"""
        if self.health_check_task:
            self.health_check_task.cancel()
            try:
                await self.health_check_task
            except asyncio.CancelledError:
                pass
        logger.info("🛑 Service Registry stopped")
    
    async def register_service(self, name: str, endpoint: str, port: int, 
                             capabilities: List[str], metadata: Dict[str, Any] = None):
        """Register a new service"""
        service_info = ServiceInfo(
            name=name,
            endpoint=endpoint,
            port=port,
            status=ServiceStatus.UNKNOWN,
            last_seen=datetime.now(),
            health_score=0.0,
            capabilities=capabilities,
            metadata=metadata or {}
        )
        
        self.services[name] = service_info
        logger.info(f"📝 Registered service: {name} at {endpoint}")
        
        # Perform initial health check
        await self._check_service_health(name)
    
    async def unregister_service(self, name: str):
        """Unregister a service"""
        if name in self.services:
            del self.services[name]
            logger.info(f"🗑️ Unregistered service: {name}")
    
    async def get_service(self, name: str) -> Optional[ServiceInfo]:
        """Get service information"""
        return self.services.get(name)
    
    async def get_services_by_capability(self, capability: str) -> List[ServiceInfo]:
        """Get all services with a specific capability"""
        return [
            service for service in self.services.values()
            if capability in service.capabilities
        ]
    
    async def get_healthy_services(self) -> List[ServiceInfo]:
        """Get all healthy services"""
        return [
            service for service in self.services.values()
            if service.status == ServiceStatus.ONLINE
        ]
    
    async def get_service_stats(self) -> Dict[str, Any]:
        """Get service registry statistics"""
        total_services = len(self.services)
        online_services = len([s for s in self.services.values() if s.status == ServiceStatus.ONLINE])
        offline_services = len([s for s in self.services.values() if s.status == ServiceStatus.OFFLINE])
        degraded_services = len([s for s in self.services.values() if s.status == ServiceStatus.DEGRADED])
        
        avg_response_time = 0.0
        if self.services:
            response_times = [s.response_time for s in self.services.values() if s.response_time > 0]
            avg_response_time = sum(response_times) / len(response_times) if response_times else 0.0
        
        return {
            "total_services": total_services,
            "online_services": online_services,
            "offline_services": offline_services,
            "degraded_services": degraded_services,
            "avg_response_time": round(avg_response_time, 2),
            "timestamp": datetime.now().isoformat()
        }
    
    async def _health_monitor_loop(self):
        """Background health monitoring loop"""
        while True:
            try:
                await self._check_all_services()
                await asyncio.sleep(self.health_check_interval)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Health monitoring error: {e}")
                await asyncio.sleep(5)
    
    async def _check_all_services(self):
        """Check health of all registered services"""
        tasks = []
        for service_name in self.services.keys():
            tasks.append(self._check_service_health(service_name))
        
        await asyncio.gather(*tasks, return_exceptions=True)
    
    async def _check_service_health(self, service_name: str):
        """Check health of a specific service"""
        service = self.services.get(service_name)
        if not service:
            return
        
        try:
            start_time = datetime.now()
            
            async with httpx.AsyncClient(timeout=self.service_timeout) as client:
                response = await client.get(f"{service.endpoint}/health")
                
                response_time = (datetime.now() - start_time).total_seconds() * 1000
                service.response_time = response_time
                service.last_seen = datetime.now()
                
                if response.status_code == 200:
                    health_data = response.json()
                    service.status = ServiceStatus.ONLINE
                    service.health_score = self._calculate_health_score(health_data, response_time)
                    
                    # Update capabilities if provided
                    if "capabilities" in health_data:
                        service.capabilities = health_data["capabilities"]
                    
                    # Update metadata
                    if "metadata" in health_data:
                        service.metadata.update(health_data["metadata"])
                    
                    logger.debug(f"✅ {service_name} healthy (score: {service.health_score:.1f})")
                else:
                    service.status = ServiceStatus.DEGRADED
                    service.health_score = 0.0
                    logger.warning(f"⚠️ {service_name} degraded (HTTP {response.status_code})")
                    
        except httpx.TimeoutException:
            service.status = ServiceStatus.OFFLINE
            service.health_score = 0.0
            logger.warning(f"⏰ {service_name} timeout")
            
        except Exception as e:
            service.status = ServiceStatus.OFFLINE
            service.health_score = 0.0
            logger.error(f"❌ {service_name} offline: {str(e)}")
    
    def _calculate_health_score(self, health_data: Dict[str, Any], response_time: float) -> float:
        """Calculate health score based on service response"""
        score = 100.0
        
        # Penalize slow response times
        if response_time > 1000:  # > 1 second
            score -= 20
        elif response_time > 500:  # > 500ms
            score -= 10
        
        # Check for specific health indicators
        if "status" in health_data:
            if health_data["status"] != "healthy":
                score -= 30
        
        # Check queue/load indicators
        if "queue_size" in health_data:
            queue_size = health_data["queue_size"]
            if queue_size > 100:
                score -= 20
            elif queue_size > 50:
                score -= 10
        
        return max(0.0, min(100.0, score))
    
    async def find_best_service(self, capability: str) -> Optional[ServiceInfo]:
        """Find the best service for a given capability"""
        available_services = await self.get_services_by_capability(capability)
        
        if not available_services:
            return None
        
        # Filter to healthy services
        healthy_services = [s for s in available_services if s.status == ServiceStatus.ONLINE]
        
        if not healthy_services:
            return None
        
        # Return service with best health score and lowest load
        best_service = max(healthy_services, 
                          key=lambda s: (s.health_score, -s.load))
        
        return best_service
    
    async def get_service_endpoints(self) -> Dict[str, str]:
        """Get all service endpoints"""
        return {
            name: service.endpoint 
            for name, service in self.services.items()
        }


# Global service registry instance
service_registry = ServiceRegistry() 