"""Metrics collection and monitoring for the orchestration framework."""

from typing import Dict, Any, Optional
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from collections import defaultdict
import structlog

logger = structlog.get_logger()


@dataclass
class Metric:
    """Represents a single metric measurement."""

    name: str
    value: float
    timestamp: datetime = field(default_factory=datetime.utcnow)
    labels: Dict[str, str] = field(default_factory=dict)


@dataclass
class Counter:
    """Counter metric (monotonically increasing)."""

    name: str
    value: int = 0
    labels: Dict[str, str] = field(default_factory=dict)

    def increment(self, amount: int = 1) -> None:
        """Increment counter."""
        self.value += amount


@dataclass
class Gauge:
    """Gauge metric (can increase or decrease)."""

    name: str
    value: float = 0.0
    labels: Dict[str, str] = field(default_factory=dict)

    def set(self, value: float) -> None:
        """Set gauge value."""
        self.value = value


class MetricsCollector:
    """Collects and aggregates metrics for the orchestration system.

    Tracks:
    - Task execution metrics
    - Agent health and performance
    - Queue depths and latencies
    - Error rates and success rates
    """

    def __init__(self) -> None:
        """Initialize metrics collector."""
        self.counters: Dict[str, Counter] = {}
        self.gauges: Dict[str, Gauge] = {}
        self.metrics_history: Dict[str, list] = defaultdict(list)
        self.created_at = datetime.utcnow()

        # Initialize standard metrics
        self._init_standard_metrics()
        logger.info("metrics_collector_initialized")

    def _init_standard_metrics(self) -> None:
        """Initialize standard metrics."""
        self.counters["tasks_submitted"] = Counter("tasks_submitted")
        self.counters["tasks_completed"] = Counter("tasks_completed")
        self.counters["tasks_failed"] = Counter("tasks_failed")
        self.counters["tasks_retried"] = Counter("tasks_retried")

        self.gauges["queue_depth"] = Gauge("queue_depth")
        self.gauges["active_tasks"] = Gauge("active_tasks")
        self.gauges["agent_count"] = Gauge("agent_count")

    def record_counter(
        self,
        name: str,
        amount: int = 1,
        labels: Optional[Dict[str, str]] = None,
    ) -> None:
        """Record counter increment.

        Args:
            name: Counter name.
            amount: Amount to increment.
            labels: Optional metric labels.
        """
        if name not in self.counters:
            self.counters[name] = Counter(name)

        self.counters[name].increment(amount)
        self._log_metric(name, self.counters[name].value, labels)

    def record_gauge(
        self,
        name: str,
        value: float,
        labels: Optional[Dict[str, str]] = None,
    ) -> None:
        """Record gauge value.

        Args:
            name: Gauge name.
            value: Gauge value.
            labels: Optional metric labels.
        """
        if name not in self.gauges:
            self.gauges[name] = Gauge(name)

        self.gauges[name].set(value)
        self._log_metric(name, value, labels)

    def record_latency(
        self,
        operation: str,
        duration_ms: float,
        labels: Optional[Dict[str, str]] = None,
    ) -> None:
        """Record operation latency.

        Args:
            operation: Operation name.
            duration_ms: Duration in milliseconds.
            labels: Optional metric labels.
        """
        metric = Metric(
            name=f"{operation}_latency_ms",
            value=duration_ms,
            labels=labels or {},
        )
        self.metrics_history[f"{operation}_latency"].append(metric)

        logger.info(
            "latency_recorded",
            operation=operation,
            duration_ms=duration_ms,
        )

    def record_error(
        self,
        error_type: str,
        labels: Optional[Dict[str, str]] = None,
    ) -> None:
        """Record an error occurrence.

        Args:
            error_type: Type of error.
            labels: Optional metric labels.
        """
        self.record_counter("errors_total", amount=1, labels=labels)
        self.record_counter(f"errors_{error_type}", amount=1, labels=labels)

        logger.warn("error_recorded", error_type=error_type)

    def get_summary(self) -> Dict[str, Any]:
        """Get metrics summary.

        Returns:
            Dictionary with current metrics and statistics.
        """
        uptime = (datetime.utcnow() - self.created_at).total_seconds()

        task_success_rate = 0
        total_tasks = (
            self.counters.get("tasks_submitted", Counter("")).value or 1
        )
        completed = (
            self.counters.get("tasks_completed", Counter("")).value
        )
        if total_tasks > 0:
            task_success_rate = (completed / total_tasks) * 100

        return {
            "uptime_seconds": uptime,
            "tasks_submitted": (
                self.counters.get("tasks_submitted", Counter("")).value
            ),
            "tasks_completed": (
                self.counters.get("tasks_completed", Counter("")).value
            ),
            "tasks_failed": (
                self.counters.get("tasks_failed", Counter("")).value
            ),
            "task_success_rate_percent": task_success_rate,
            "queue_depth": (
                self.gauges.get("queue_depth", Gauge("")).value
            ),
            "active_tasks": (
                self.gauges.get("active_tasks", Gauge("")).value
            ),
            "agent_count": (
                self.gauges.get("agent_count", Gauge("")).value
            ),
        }

    def _log_metric(
        self,
        name: str,
        value: float,
        labels: Optional[Dict[str, str]] = None,
    ) -> None:
        """Log metric recording.

        Args:
            name: Metric name.
            value: Metric value.
            labels: Optional labels.
        """
        log_data = {"metric": name, "value": value}
        if labels:
            log_data["labels"] = labels
        logger.info("metric_recorded", **log_data)
