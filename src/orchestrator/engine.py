"""Core orchestration engine for multi-agent coordination."""

from typing import Dict, List, Any, Optional
import asyncio
import logging
from dataclasses import dataclass, field
from enum import Enum
import uuid
from datetime import datetime
import json

import structlog

logger = structlog.get_logger()


class TaskStatus(Enum):
    """Enumeration of task execution states."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class AgentTask:
    """Represents a task to be executed by an agent."""

    task_id: str
    task_type: str
    payload: Dict[str, Any]
    priority: int = 0
    created_at: datetime = field(default_factory=datetime.utcnow)
    assigned_agent: Optional[str] = None
    status: TaskStatus = TaskStatus.PENDING
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    retry_count: int = 0
    max_retries: int = 3


@dataclass
class TaskResult:
    """Result of task execution."""

    task_id: str
    status: TaskStatus
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    execution_time_ms: float = 0.0


class OrchestrationEngine:
    """Core orchestration engine for multi-agent coordination.

    Manages task routing, scheduling, and inter-agent communication.
    Supports async execution, priority queuing, and fault tolerance.
    """

    def __init__(self, config: Dict[str, Any]) -> None:
        """Initialize the orchestration engine.

        Args:
            config: Configuration dictionary with keys:
                - max_workers: Maximum concurrent agents (default: 8)
                - redis_url: Redis connection URL
                - log_level: Logging level (default: INFO)
        """
        self.config = config
        self.max_workers = config.get("max_workers", 8)
        self.redis_url = config.get("redis_url", "redis://localhost:6379")
        self.log_level = config.get("log_level", "INFO")

        self.agents: Dict[str, "BaseAgent"] = {}
        self.task_queue: asyncio.PriorityQueue = asyncio.PriorityQueue()
        self.tasks: Dict[str, AgentTask] = {}
        self.running = False
        self.worker_semaphore = asyncio.Semaphore(self.max_workers)

        logger.info(
            "engine_initialized",
            max_workers=self.max_workers,
            redis_url=self.redis_url,
        )

    async def register_agent(self, agent: "BaseAgent") -> None:
        """Register a new agent with the orchestration engine.

        Args:
            agent: Agent instance to register.
        """
        self.agents[agent.name] = agent
        logger.info(
            "agent_registered",
            agent_name=agent.name,
            capabilities=agent.get_capabilities(),
        )

    async def submit_task(
        self,
        task_type: str,
        payload: Dict[str, Any],
        priority: int = 0,
    ) -> str:
        """Submit a task for execution.

        Args:
            task_type: Type of task to execute.
            payload: Task payload/data.
            priority: Priority level (higher = more urgent).

        Returns:
            Task ID for tracking.
        """
        task_id = str(uuid.uuid4())
        task = AgentTask(
            task_id=task_id,
            task_type=task_type,
            payload=payload,
            priority=priority,
        )
        self.tasks[task_id] = task

        # Queue with negative priority for max-heap behavior
        await self.task_queue.put((-priority, task_id, task))
        logger.info(
            "task_submitted",
            task_id=task_id,
            task_type=task_type,
            priority=priority,
        )

        return task_id

    async def get_status(self, task_id: str) -> Optional[AgentTask]:
        """Get current status of a task.

        Args:
            task_id: ID of task to check.

        Returns:
            AgentTask with current status, or None if not found.
        """
        return self.tasks.get(task_id)

    async def start(self) -> None:
        """Start the orchestration engine and worker pool."""
        self.running = True
        logger.info("orchestration_engine_started")

        # Start worker tasks
        workers = [
            asyncio.create_task(self._process_queue())
            for _ in range(self.max_workers)
        ]
        await asyncio.gather(*workers)

    async def _process_queue(self) -> None:
        """Worker process for handling tasks from the queue."""
        while self.running:
            try:
                async with self.worker_semaphore:
                    # Get next task with timeout
                    try:
                        _, task_id, task = await asyncio.wait_for(
                            self.task_queue.get(), timeout=1.0
                        )
                    except asyncio.TimeoutError:
                        continue

                    # Route and execute task
                    await self._execute_task(task)

            except Exception as e:
                logger.error("worker_error", error=str(e))
                await asyncio.sleep(0.1)

    async def _execute_task(self, task: AgentTask) -> None:
        """Execute a task by routing to appropriate agent.

        Args:
            task: Task to execute.
        """
        try:
            task.status = TaskStatus.RUNNING
            start_time = datetime.utcnow()

            # Route task to appropriate agent
            agent = await self._route_task(task)
            if not agent:
                task.status = TaskStatus.FAILED
                task.error = "No suitable agent found"
                logger.warn(
                    "task_routing_failed",
                    task_id=task.task_id,
                    task_type=task.task_type,
                )
                return

            task.assigned_agent = agent.name

            # Execute task
            result = await agent.process_task(task)
            task.result = result.result
            task.status = TaskStatus.COMPLETED

            execution_time = (datetime.utcnow() - start_time).total_seconds() * 1000
            logger.info(
                "task_completed",
                task_id=task.task_id,
                agent=agent.name,
                execution_time_ms=execution_time,
            )

        except Exception as e:
            task.retry_count += 1
            if task.retry_count < task.max_retries:
                task.status = TaskStatus.PENDING
                # Re-queue task for retry
                await self.task_queue.put(
                    (-task.priority, task.task_id, task)
                )
                logger.warn(
                    "task_retry",
                    task_id=task.task_id,
                    retry_count=task.retry_count,
                    error=str(e),
                )
            else:
                task.status = TaskStatus.FAILED
                task.error = str(e)
                logger.error(
                    "task_failed",
                    task_id=task.task_id,
                    error=str(e),
                    retry_count=task.retry_count,
                )

    async def _route_task(self, task: AgentTask) -> Optional["BaseAgent"]:
        """Route task to the best-suited agent.

        Args:
            task: Task to route.

        Returns:
            Agent to handle the task, or None if no match.
        """
        # Find agents that can handle this task type
        suitable_agents = [
            agent
            for agent in self.agents.values()
            if task.task_type in agent.get_capabilities()
        ]

        if not suitable_agents:
            return None

        # Select agent with lowest load (simplified strategy)
        return min(suitable_agents, key=lambda a: a.current_load)

    async def shutdown(self) -> None:
        """Gracefully shutdown the orchestration engine."""
        self.running = False
        logger.info("orchestration_engine_shutdown_initiated")

        # Allow time for tasks to complete
        await asyncio.sleep(1)

        # Shutdown all agents
        shutdown_tasks = [agent.shutdown() for agent in self.agents.values()]
        await asyncio.gather(*shutdown_tasks, return_exceptions=True)

        logger.info("orchestration_engine_shutdown_complete")
