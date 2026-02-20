"""Abstract base class for all agents in the orchestration framework."""

from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
import asyncio
import structlog
from datetime import datetime

logger = structlog.get_logger()


class BaseAgent(ABC):
    """Abstract base class for all agent implementations.

    Provides common functionality including logging, retry logic,
    state tracking, and health monitoring.
    """

    def __init__(self, name: str, max_retries: int = 3) -> None:
        """Initialize the base agent.

        Args:
            name: Unique name for the agent.
            max_retries: Maximum number of retries for failed tasks.
        """
        self.name = name
        self.max_retries = max_retries
        self.current_load = 0
        self.total_tasks_processed = 0
        self.successful_tasks = 0
        self.failed_tasks = 0
        self.created_at = datetime.utcnow()
        self._is_healthy = True

        logger.info("agent_initialized", agent_name=name)

    @abstractmethod
    async def process_task(self, task: Any) -> Any:
        """Process an assigned task.

        Args:
            task: Task to process.

        Returns:
            Task result.
        """
        pass

    @abstractmethod
    def get_capabilities(self) -> List[str]:
        """Return list of task types this agent can handle.

        Returns:
            List of supported task type identifiers.
        """
        pass

    async def health_check(self) -> bool:
        """Verify agent is operational and responsive.

        Returns:
            True if agent is healthy, False otherwise.
        """
        try:
            # Simple health check - can be overridden by subclasses
            response_time = await self._measure_response_time()
            is_healthy = response_time < 5000  # 5 second threshold
            self._is_healthy = is_healthy

            if not is_healthy:
                logger.warn(
                    "agent_unhealthy",
                    agent_name=self.name,
                    response_time_ms=response_time,
                )

            return is_healthy

        except Exception as e:
            logger.error("health_check_failed", agent_name=self.name, error=str(e))
            self._is_healthy = False
            return False

    async def shutdown(self) -> None:
        """Gracefully shutdown the agent.

        Can be overridden by subclasses for cleanup.
        """
        logger.info(
            "agent_shutdown",
            agent_name=self.name,
            tasks_processed=self.total_tasks_processed,
            successful_tasks=self.successful_tasks,
        )

    def get_status(self) -> Dict[str, Any]:
        """Get current agent status and metrics.

        Returns:
            Dictionary with agent metrics and state.
        """
        uptime_seconds = (
            datetime.utcnow() - self.created_at
        ).total_seconds()
        success_rate = (
            self.successful_tasks / max(1, self.total_tasks_processed)
        )

        return {
            "name": self.name,
            "is_healthy": self._is_healthy,
            "current_load": self.current_load,
            "total_tasks_processed": self.total_tasks_processed,
            "successful_tasks": self.successful_tasks,
            "failed_tasks": self.failed_tasks,
            "success_rate": success_rate,
            "uptime_seconds": uptime_seconds,
            "capabilities": self.get_capabilities(),
        }

    async def _measure_response_time(self) -> float:
        """Measure response time of the agent.

        Returns:
            Response time in milliseconds.
        """
        start = datetime.utcnow()
        await asyncio.sleep(0.01)  # Simulate work
        elapsed_ms = (datetime.utcnow() - start).total_seconds() * 1000
        return elapsed_ms

    async def _execute_with_retry(
        self, func, *args, **kwargs
    ) -> Optional[Any]:
        """Execute a function with retry logic.

        Args:
            func: Async function to execute.
            *args: Positional arguments.
            **kwargs: Keyword arguments.

        Returns:
            Function result or None if all retries fail.
        """
        for attempt in range(self.max_retries):
            try:
                result = await func(*args, **kwargs)
                return result
            except Exception as e:
                if attempt == self.max_retries - 1:
                    logger.error(
                        "task_failed_after_retries",
                        agent_name=self.name,
                        attempts=attempt + 1,
                        error=str(e),
                    )
                    raise
                else:
                    wait_time = 2 ** attempt  # Exponential backoff
                    logger.warn(
                        "task_retry",
                        agent_name=self.name,
                        attempt=attempt + 1,
                        wait_seconds=wait_time,
                    )
                    await asyncio.sleep(wait_time)

    def _log_task_execution(
        self,
        task_id: str,
        status: str,
        duration_ms: float,
        **extra_context
    ) -> None:
        """Log task execution details.

        Args:
            task_id: ID of executed task.
            status: Execution status (success, failure, etc).
            duration_ms: Execution duration in milliseconds.
            **extra_context: Additional context to log.
        """
        logger.info(
            "task_executed",
            agent_name=self.name,
            task_id=task_id,
            status=status,
            duration_ms=duration_ms,
            **extra_context,
        )
