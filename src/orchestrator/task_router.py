"""Intelligent task routing based on agent capabilities and load."""

from typing import Dict, List, Optional, Any
import structlog
from dataclasses import dataclass

logger = structlog.get_logger()


@dataclass
class AgentCapability:
    """Represents an agent's capability to handle certain task types."""

    agent_name: str
    task_types: List[str]
    current_load: int
    success_rate: float
    avg_processing_time_ms: float


class TaskRouter:
    """Intelligent router for distributing tasks to agents.

    Considers:
    - Agent capabilities and skill match
    - Current load and queue depth
    - Historical success rates
    - Performance characteristics
    """

    def __init__(self) -> None:
        """Initialize the task router."""
        self.agent_capabilities: Dict[str, AgentCapability] = {}
        self.routing_history: List[Dict[str, Any]] = []

    def register_agent(self, capability: AgentCapability) -> None:
        """Register an agent's capabilities.

        Args:
            capability: Agent capability descriptor.
        """
        self.agent_capabilities[capability.agent_name] = capability
        logger.info(
            "agent_capability_registered",
            agent_name=capability.agent_name,
            task_types=capability.task_types,
        )

    def find_optimal_agent(
        self, task_type: str, payload: Optional[Dict[str, Any]] = None
    ) -> Optional[str]:
        """Find the optimal agent for a given task.

        Uses multi-factor scoring:
        1. Capability match (exact type match required)
        2. Current load (lower is better)
        3. Success rate (higher is better)
        4. Processing time (faster is better)

        Args:
            task_type: Type of task to route.
            payload: Optional task payload for context.

        Returns:
            Agent name, or None if no suitable agent.
        """
        # Filter agents that can handle this task type
        candidates = [
            cap
            for cap in self.agent_capabilities.values()
            if task_type in cap.task_types
        ]

        if not candidates:
            logger.warn("no_suitable_agent_found", task_type=task_type)
            return None

        # Score each candidate
        scored = []
        for cap in candidates:
            score = self._calculate_score(cap)
            scored.append((cap.agent_name, score, cap))

        # Select highest scoring agent
        best_agent, best_score, best_cap = max(scored, key=lambda x: x[1])

        self.routing_history.append({
            "task_type": task_type,
            "selected_agent": best_agent,
            "score": best_score,
        })

        logger.info(
            "task_routed",
            task_type=task_type,
            agent=best_agent,
            score=best_score,
            load=best_cap.current_load,
        )

        return best_agent

    def _calculate_score(self, capability: AgentCapability) -> float:
        """Calculate composite score for agent selection.

        Args:
            capability: Agent capability to score.

        Returns:
            Numerical score (higher is better).
        """
        # Normalize factors (0-1 range)
        load_factor = max(0, 1 - (capability.current_load / 100))  # Prefer low load
        success_factor = capability.success_rate  # Already 0-1
        speed_factor = max(0, 1 - (capability.avg_processing_time_ms / 5000))  # Prefer fast

        # Weighted combination
        score = (
            load_factor * 0.4 +
            success_factor * 0.4 +
            speed_factor * 0.2
        )

        return score

    def get_routing_statistics(self) -> Dict[str, Any]:
        """Get routing decision statistics.

        Returns:
            Dictionary with routing metrics.
        """
        if not self.routing_history:
            return {}

        task_type_counts = {}
        for entry in self.routing_history:
            task_type = entry["task_type"]
            task_type_counts[task_type] = task_type_counts.get(task_type, 0) + 1

        return {
            "total_routing_decisions": len(self.routing_history),
            "task_types_seen": len(task_type_counts),
            "task_type_distribution": task_type_counts,
        }

    def update_agent_metrics(
        self,
        agent_name: str,
        current_load: int,
        success_rate: float,
        avg_time_ms: float,
    ) -> None:
        """Update agent performance metrics.

        Args:
            agent_name: Name of agent to update.
            current_load: Current queue depth.
            success_rate: Task success rate (0-1).
            avg_time_ms: Average processing time in milliseconds.
        """
        if agent_name in self.agent_capabilities:
            cap = self.agent_capabilities[agent_name]
            cap.current_load = current_load
            cap.success_rate = success_rate
            cap.avg_processing_time_ms = avg_time_ms
