"""Unit tests for orchestration engine."""

import pytest
import asyncio
from typing import List

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from orchestrator.engine import (
    OrchestrationEngine,
    TaskStatus,
    AgentTask,
)
from agents.base_agent import BaseAgent


class MockAgent(BaseAgent):
    """Mock agent for testing."""

    def __init__(self, name: str):
        super().__init__(name)
        self.processed_tasks = []

    def get_capabilities(self) -> List[str]:
        return ["test_task"]

    async def process_task(self, task: AgentTask):
        self.processed_tasks.append(task.task_id)
        return {
            "task_id": task.task_id,
            "status": "success",
            "result": "processed",
        }


@pytest.fixture
async def engine():
    """Create orchestration engine for testing."""
    config = {
        "max_workers": 2,
        "redis_url": "redis://localhost:6379",
        "log_level": "DEBUG",
    }
    eng = OrchestrationEngine(config)
    yield eng


@pytest.mark.asyncio
async def test_engine_initialization():
    """Test engine initialization."""
    config = {"max_workers": 4}
    engine = OrchestrationEngine(config)
    assert engine.max_workers == 4
    assert len(engine.agents) == 0


@pytest.mark.asyncio
async def test_agent_registration():
    """Test agent registration."""
    engine = OrchestrationEngine({"max_workers": 2})
    agent = MockAgent("test-agent")

    await engine.register_agent(agent)

    assert "test-agent" in engine.agents
    assert engine.agents["test-agent"] == agent


@pytest.mark.asyncio
async def test_task_submission():
    """Test task submission."""
    engine = OrchestrationEngine({"max_workers": 2})
    task_id = await engine.submit_task(
        task_type="test_task",
        payload={"data": "test"},
        priority=1,
    )

    assert task_id in engine.tasks
    task = engine.tasks[task_id]
    assert task.status == TaskStatus.PENDING
    assert task.task_type == "test_task"


@pytest.mark.asyncio
async def test_get_status():
    """Test getting task status."""
    engine = OrchestrationEngine({"max_workers": 2})
    task_id = await engine.submit_task(
        task_type="test_task",
        payload={"data": "test"},
    )

    status = await engine.get_status(task_id)
    assert status is not None
    assert status.task_id == task_id


@pytest.mark.asyncio
async def test_routing():
    """Test task routing to agent."""
    engine = OrchestrationEngine({"max_workers": 2})
    agent = MockAgent("router-test")
    await engine.register_agent(agent)

    task = AgentTask(
        task_id="test-123",
        task_type="test_task",
        payload={"data": "test"},
    )

    routed_agent = await engine._route_task(task)
    assert routed_agent == agent


@pytest.mark.asyncio
async def test_no_suitable_agent():
    """Test routing when no agent matches."""
    engine = OrchestrationEngine({"max_workers": 2})
    agent = MockAgent("router-test")
    await engine.register_agent(agent)

    task = AgentTask(
        task_id="test-123",
        task_type="unknown_task",
        payload={},
    )

    routed_agent = await engine._route_task(task)
    assert routed_agent is None


def test_agent_status():
    """Test agent status reporting."""
    agent = MockAgent("status-test")
    status = agent.get_status()

    assert status["name"] == "status-test"
    assert status["is_healthy"] == True
    assert status["total_tasks_processed"] == 0
    assert "test_task" in status["capabilities"]


@pytest.mark.asyncio
async def test_health_check():
    """Test agent health check."""
    agent = MockAgent("health-test")
    is_healthy = await agent.health_check()
    assert is_healthy == True


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
