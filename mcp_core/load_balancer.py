"""
Load Balancer - Intelligent routing with circuit breaker pattern
Handles load distribution, fault tolerance, and service resilience
"""

import asyncio
import time
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass
from enum import Enum
import random
import statistics

from .logging_config import setup_logging
from .service_registry import ServiceInfo, ServiceStatus

logger = setup_logging("load_balancer")


class LoadBalancingStrategy(str, Enum):
    ROUND_ROBIN = "round_robin"
    LEAST_CONNECTIONS = "least_connections"
    WEIGHTED_ROUND_ROBIN = "weighted_round_robin"
    RESPONSE_TIME = "response_time"
    HEALTH_SCORE = "health_score"


class CircuitBreakerState(str, Enum):
    CLOSED = "closed"      # Normal operation
    OPEN = "open"          # Failing, reject requests
    HALF_OPEN = "half_open"  # Testing if service recovered


@dataclass
class ServiceEndpoint:
    """Service endpoint with load balancing metadata"""
    service_info: ServiceInfo
    active_connections: int = 0
    total_requests: int = 0
    failed_requests: int = 0
    last_response_time: float = 0.0
    circuit_breaker_state: CircuitBreakerState = CircuitBreakerState.CLOSED
    circuit_breaker_failures: int = 0
    circuit_breaker_last_failure: float = 0.0
    circuit_breaker_threshold: int = 5
    circuit_breaker_timeout: float = 60.0  # seconds


class LoadBalancer:
    """Intelligent load balancer with circuit breaker pattern"""
    
    def __init__(self, strategy: LoadBalancingStrategy = LoadBalancingStrategy.HEALTH_SCORE):
        self.strategy = strategy
        self.endpoints: Dict[str, ServiceEndpoint] = {}
        self.current_index = 0
        self.response_times: Dict[str, List[float]] = {}
        self.max_response_time_history = 10
        
    def register_service(self, service_info: ServiceInfo):
        """Register a service for load balancing"""
        endpoint = ServiceEndpoint(service_info=service_info)
        self.endpoints[service_info.name] = endpoint
        self.response_times[service_info.name] = []
        logger.info(f"📊 Registered {service_info.name} for load balancing")
    
    def unregister_service(self, service_name: str):
        """Unregister a service"""
        if service_name in self.endpoints:
            del self.endpoints[service_name]
        if service_name in self.response_times:
            del self.response_times[service_name]
        logger.info(f"🗑️ Unregistered {service_name} from load balancer")
    
    async def get_next_endpoint(self, capability: str = None) -> Optional[ServiceEndpoint]:
        """Get next available endpoint based on strategy"""
        available_endpoints = self._get_available_endpoints()
        
        if not available_endpoints:
            return None
        
        if capability:
            available_endpoints = [
                ep for ep in available_endpoints 
                if capability in ep.service_info.capabilities
            ]
        
        if not available_endpoints:
            return None
        
        if self.strategy == LoadBalancingStrategy.ROUND_ROBIN:
            return self._round_robin_select(available_endpoints)
        elif self.strategy == LoadBalancingStrategy.LEAST_CONNECTIONS:
            return self._least_connections_select(available_endpoints)
        elif self.strategy == LoadBalancingStrategy.WEIGHTED_ROUND_ROBIN:
            return self._weighted_round_robin_select(available_endpoints)
        elif self.strategy == LoadBalancingStrategy.RESPONSE_TIME:
            return self._response_time_select(available_endpoints)
        elif self.strategy == LoadBalancingStrategy.HEALTH_SCORE:
            return self._health_score_select(available_endpoints)
        else:
            return random.choice(available_endpoints)
    
    def _get_available_endpoints(self) -> List[ServiceEndpoint]:
        """Get endpoints that are available (not circuit breaker open)"""
        return [
            endpoint for endpoint in self.endpoints.values()
            if endpoint.circuit_breaker_state != CircuitBreakerState.OPEN
        ]
    
    def _round_robin_select(self, endpoints: List[ServiceEndpoint]) -> ServiceEndpoint:
        """Round robin selection"""
        if not endpoints:
            return None
        
        endpoint = endpoints[self.current_index % len(endpoints)]
        self.current_index += 1
        return endpoint
    
    def _least_connections_select(self, endpoints: List[ServiceEndpoint]) -> ServiceEndpoint:
        """Select endpoint with least active connections"""
        return min(endpoints, key=lambda ep: ep.active_connections)
    
    def _weighted_round_robin_select(self, endpoints: List[ServiceEndpoint]) -> ServiceEndpoint:
        """Weighted round robin based on health score"""
        if not endpoints:
            return None
        
        # Calculate weights based on health scores
        total_weight = sum(ep.service_info.health_score for ep in endpoints)
        if total_weight == 0:
            return random.choice(endpoints)
        
        # Create weighted selection
        weights = [ep.service_info.health_score / total_weight for ep in endpoints]
        return random.choices(endpoints, weights=weights)[0]
    
    def _response_time_select(self, endpoints: List[ServiceEndpoint]) -> ServiceEndpoint:
        """Select endpoint with best average response time"""
        best_endpoint = None
        best_avg_time = float('inf')
        
        for endpoint in endpoints:
            response_times = self.response_times.get(endpoint.service_info.name, [])
            if response_times:
                avg_time = statistics.mean(response_times)
                if avg_time < best_avg_time:
                    best_avg_time = avg_time
                    best_endpoint = endpoint
        
        return best_endpoint or random.choice(endpoints)
    
    def _health_score_select(self, endpoints: List[ServiceEndpoint]) -> ServiceEndpoint:
        """Select endpoint with highest health score"""
        return max(endpoints, key=lambda ep: ep.service_info.health_score)
    
    async def execute_with_load_balancing(self, 
                                        capability: str,
                                        operation: Callable,
                                        *args, **kwargs) -> Any:
        """Execute operation with load balancing and circuit breaker"""
        max_retries = 3
        retry_count = 0
        
        while retry_count < max_retries:
            endpoint = await self.get_next_endpoint(capability)
            if not endpoint:
                raise Exception(f"No available endpoints for capability: {capability}")
            
            # Check circuit breaker
            if endpoint.circuit_breaker_state == CircuitBreakerState.OPEN:
                if time.time() - endpoint.circuit_breaker_last_failure > endpoint.circuit_breaker_timeout:
                    endpoint.circuit_breaker_state = CircuitBreakerState.HALF_OPEN
                    logger.info(f"🔄 Circuit breaker half-open for {endpoint.service_info.name}")
                else:
                    # Try next endpoint
                    retry_count += 1
                    continue
            
            # Execute operation
            try:
                endpoint.active_connections += 1
                endpoint.total_requests += 1
                
                start_time = time.time()
                result = await operation(endpoint.service_info, *args, **kwargs)
                response_time = (time.time() - start_time) * 1000
                
                # Update metrics
                endpoint.active_connections -= 1
                endpoint.last_response_time = response_time
                self._update_response_time_history(endpoint.service_info.name, response_time)
                
                # Circuit breaker success
                if endpoint.circuit_breaker_state == CircuitBreakerState.HALF_OPEN:
                    endpoint.circuit_breaker_state = CircuitBreakerState.CLOSED
                    endpoint.circuit_breaker_failures = 0
                    logger.info(f"✅ Circuit breaker closed for {endpoint.service_info.name}")
                
                return result
                
            except Exception as e:
                endpoint.active_connections -= 1
                endpoint.failed_requests += 1
                endpoint.circuit_breaker_failures += 1
                endpoint.circuit_breaker_last_failure = time.time()
                
                # Update circuit breaker state
                if endpoint.circuit_breaker_failures >= endpoint.circuit_breaker_threshold:
                    endpoint.circuit_breaker_state = CircuitBreakerState.OPEN
                    logger.warning(f"🚨 Circuit breaker opened for {endpoint.service_info.name}")
                
                logger.error(f"❌ Request failed for {endpoint.service_info.name}: {str(e)}")
                retry_count += 1
        
        raise Exception(f"All endpoints failed after {max_retries} retries")
    
    def _update_response_time_history(self, service_name: str, response_time: float):
        """Update response time history for a service"""
        if service_name not in self.response_times:
            self.response_times[service_name] = []
        
        history = self.response_times[service_name]
        history.append(response_time)
        
        # Keep only recent history
        if len(history) > self.max_response_time_history:
            history.pop(0)
    
    def get_load_balancer_stats(self) -> Dict[str, Any]:
        """Get load balancer statistics"""
        total_endpoints = len(self.endpoints)
        available_endpoints = len(self._get_available_endpoints())
        open_circuit_breakers = len([
            ep for ep in self.endpoints.values()
            if ep.circuit_breaker_state == CircuitBreakerState.OPEN
        ])
        
        total_requests = sum(ep.total_requests for ep in self.endpoints.values())
        total_failures = sum(ep.failed_requests for ep in self.endpoints.values())
        failure_rate = (total_failures / total_requests * 100) if total_requests > 0 else 0
        
        avg_response_times = {}
        for service_name, times in self.response_times.items():
            if times:
                avg_response_times[service_name] = round(statistics.mean(times), 2)
        
        return {
            "strategy": self.strategy,
            "total_endpoints": total_endpoints,
            "available_endpoints": available_endpoints,
            "open_circuit_breakers": open_circuit_breakers,
            "total_requests": total_requests,
            "total_failures": total_failures,
            "failure_rate": round(failure_rate, 2),
            "avg_response_times": avg_response_times,
            "timestamp": time.time()
        }
    
    def update_service_info(self, service_name: str, service_info: ServiceInfo):
        """Update service information in load balancer"""
        if service_name in self.endpoints:
            self.endpoints[service_name].service_info = service_info


# Global load balancer instance
load_balancer = LoadBalancer(strategy=LoadBalancingStrategy.HEALTH_SCORE) 