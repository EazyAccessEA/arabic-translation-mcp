"""
Metrics & Monitoring - Comprehensive system monitoring
Handles performance metrics, error tracking, and system health monitoring
"""

import time
import asyncio
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from collections import defaultdict, deque
import statistics
import json

from .logging_config import setup_logging

logger = setup_logging("metrics")


@dataclass
class MetricPoint:
    """Individual metric data point"""
    timestamp: float
    value: float
    labels: Dict[str, str] = field(default_factory=dict)


@dataclass
class MetricSeries:
    """Series of metric data points"""
    name: str
    description: str
    unit: str
    points: deque = field(default_factory=lambda: deque(maxlen=1000))
    labels: Dict[str, str] = field(default_factory=dict)


class MetricsCollector:
    """Comprehensive metrics collection system"""
    
    def __init__(self):
        self.metrics: Dict[str, MetricSeries] = {}
        self.counters: Dict[str, int] = defaultdict(int)
        self.gauges: Dict[str, float] = {}
        self.histograms: Dict[str, List[float]] = defaultdict(list)
        self.start_time = time.time()
        
        # System metrics
        self._init_system_metrics()
    
    def _init_system_metrics(self):
        """Initialize system-level metrics"""
        self.register_metric("mcp_core_uptime", "MCP Core uptime in seconds", "seconds")
        self.register_metric("mcp_core_requests_total", "Total requests processed", "requests")
        self.register_metric("mcp_core_requests_duration", "Request duration", "milliseconds")
        self.register_metric("mcp_core_errors_total", "Total errors", "errors")
        self.register_metric("mcp_core_contexts_active", "Active contexts", "contexts")
        self.register_metric("mcp_core_contexts_total", "Total contexts created", "contexts")
        self.register_metric("mcp_core_services_online", "Online services", "services")
        self.register_metric("mcp_core_services_total", "Total services", "services")
        self.register_metric("mcp_core_load_balancer_requests", "Load balancer requests", "requests")
        self.register_metric("mcp_core_load_balancer_failures", "Load balancer failures", "failures")
    
    def register_metric(self, name: str, description: str, unit: str, labels: Dict[str, str] = None):
        """Register a new metric"""
        self.metrics[name] = MetricSeries(
            name=name,
            description=description,
            unit=unit,
            labels=labels or {}
        )
        logger.info(f"📊 Registered metric: {name}")
    
    def record_value(self, metric_name: str, value: float, labels: Dict[str, str] = None):
        """Record a metric value"""
        if metric_name not in self.metrics:
            logger.warning(f"Unknown metric: {metric_name}")
            return
        
        metric = self.metrics[metric_name]
        point = MetricPoint(
            timestamp=time.time(),
            value=value,
            labels=labels or {}
        )
        metric.points.append(point)
    
    def increment_counter(self, counter_name: str, value: int = 1):
        """Increment a counter"""
        self.counters[counter_name] += value
    
    def set_gauge(self, gauge_name: str, value: float):
        """Set a gauge value"""
        self.gauges[gauge_name] = value
    
    def record_histogram(self, histogram_name: str, value: float):
        """Record a histogram value"""
        self.histograms[histogram_name].append(value)
        # Keep only recent values
        if len(self.histograms[histogram_name]) > 1000:
            self.histograms[histogram_name] = self.histograms[histogram_name][-500:]
    
    def get_metric_stats(self, metric_name: str, window_minutes: int = 5) -> Dict[str, Any]:
        """Get statistics for a metric over a time window"""
        if metric_name not in self.metrics:
            return {}
        
        metric = self.metrics[metric_name]
        cutoff_time = time.time() - (window_minutes * 60)
        
        # Filter points within window
        recent_points = [
            point for point in metric.points
            if point.timestamp >= cutoff_time
        ]
        
        if not recent_points:
            return {
                "metric": metric_name,
                "window_minutes": window_minutes,
                "count": 0,
                "min": 0,
                "max": 0,
                "avg": 0,
                "unit": metric.unit
            }
        
        values = [point.value for point in recent_points]
        
        return {
            "metric": metric_name,
            "window_minutes": window_minutes,
            "count": len(values),
            "min": min(values),
            "max": max(values),
            "avg": statistics.mean(values),
            "median": statistics.median(values),
            "unit": metric.unit,
            "latest_value": values[-1] if values else 0
        }
    
    def get_all_metrics(self) -> Dict[str, Any]:
        """Get all current metrics"""
        metrics_data = {}
        
        # Get metric series data
        for name, metric in self.metrics.items():
            if metric.points:
                latest_point = metric.points[-1]
                metrics_data[name] = {
                    "description": metric.description,
                    "unit": metric.unit,
                    "latest_value": latest_point.value,
                    "latest_timestamp": latest_point.timestamp,
                    "total_points": len(metric.points)
                }
        
        # Add counters
        metrics_data["counters"] = dict(self.counters)
        
        # Add gauges
        metrics_data["gauges"] = dict(self.gauges)
        
        # Add histogram summaries
        histogram_summaries = {}
        for name, values in self.histograms.items():
            if values:
                histogram_summaries[name] = {
                    "count": len(values),
                    "min": min(values),
                    "max": max(values),
                    "avg": statistics.mean(values),
                    "median": statistics.median(values),
                    "p95": self._percentile(values, 95),
                    "p99": self._percentile(values, 99)
                }
        metrics_data["histograms"] = histogram_summaries
        
        return metrics_data
    
    def _percentile(self, values: List[float], percentile: int) -> float:
        """Calculate percentile of values"""
        if not values:
            return 0.0
        sorted_values = sorted(values)
        index = (percentile / 100) * (len(sorted_values) - 1)
        if index.is_integer():
            return sorted_values[int(index)]
        else:
            lower = sorted_values[int(index)]
            upper = sorted_values[int(index) + 1]
            return lower + (upper - lower) * (index - int(index))
    
    def get_system_health(self) -> Dict[str, Any]:
        """Get overall system health metrics"""
        uptime = time.time() - self.start_time
        
        # Calculate error rate
        total_requests = self.counters.get("mcp_core_requests_total", 0)
        total_errors = self.counters.get("mcp_core_errors_total", 0)
        error_rate = (total_errors / total_requests * 100) if total_requests > 0 else 0
        
        # Calculate average response time
        response_times = self.histograms.get("mcp_core_requests_duration", [])
        avg_response_time = statistics.mean(response_times) if response_times else 0
        
        # Service health
        online_services = self.gauges.get("mcp_core_services_online", 0)
        total_services = self.gauges.get("mcp_core_services_total", 0)
        service_health = (online_services / total_services * 100) if total_services > 0 else 0
        
        return {
            "uptime_seconds": uptime,
            "uptime_formatted": str(timedelta(seconds=int(uptime))),
            "total_requests": total_requests,
            "total_errors": total_errors,
            "error_rate_percent": round(error_rate, 2),
            "avg_response_time_ms": round(avg_response_time, 2),
            "online_services": int(online_services),
            "total_services": int(total_services),
            "service_health_percent": round(service_health, 2),
            "active_contexts": self.gauges.get("mcp_core_contexts_active", 0),
            "total_contexts": self.counters.get("mcp_core_contexts_total", 0),
            "load_balancer_requests": self.counters.get("mcp_core_load_balancer_requests", 0),
            "load_balancer_failures": self.counters.get("mcp_core_load_balancer_failures", 0),
            "timestamp": datetime.now().isoformat()
        }
    
    def export_prometheus_format(self) -> str:
        """Export metrics in Prometheus format"""
        lines = []
        
        # Add metric series
        for name, metric in self.metrics.items():
            if metric.points:
                latest_point = metric.points[-1]
                labels_str = ""
                if latest_point.labels:
                    labels_str = "{" + ",".join([f'{k}="{v}"' for k, v in latest_point.labels.items()]) + "}"
                lines.append(f'# HELP {name} {metric.description}')
                lines.append(f'# TYPE {name} gauge')
                lines.append(f'{name}{labels_str} {latest_point.value}')
        
        # Add counters
        for name, value in self.counters.items():
            lines.append(f'# TYPE {name} counter')
            lines.append(f'{name} {value}')
        
        # Add gauges
        for name, value in self.gauges.items():
            lines.append(f'# TYPE {name} gauge')
            lines.append(f'{name} {value}')
        
        # Add histograms
        for name, values in self.histograms.items():
            if values:
                lines.append(f'# TYPE {name}_bucket histogram')
                lines.append(f'{name}_count {len(values)}')
                lines.append(f'{name}_sum {sum(values)}')
                lines.append(f'{name}_avg {statistics.mean(values)}')
        
        return "\n".join(lines)


class MetricsMiddleware:
    """FastAPI middleware for automatic metrics collection"""
    
    def __init__(self, metrics_collector: MetricsCollector):
        self.metrics = metrics_collector
    
    async def __call__(self, request, call_next):
        start_time = time.time()
        
        # Record request
        self.metrics.increment_counter("mcp_core_requests_total")
        
        try:
            response = await call_next(request)
            
            # Record successful request
            duration = (time.time() - start_time) * 1000
            self.metrics.record_histogram("mcp_core_requests_duration", duration)
            self.metrics.record_value("mcp_core_requests_duration", duration)
            
            return response
            
        except Exception as e:
            # Record error
            self.metrics.increment_counter("mcp_core_errors_total")
            logger.error(f"Request error: {str(e)}")
            raise


# Global metrics collector
metrics_collector = MetricsCollector() 