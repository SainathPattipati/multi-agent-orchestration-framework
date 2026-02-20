"""Complete manufacturing workflow example using the orchestration framework.

Demonstrates:
- Order processing
- Quality checking
- Inventory management
- Fulfillment coordination
- Customer notification
"""

import asyncio
from typing import Dict, List, Any
import sys
import os

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from orchestrator.engine import OrchestrationEngine, AgentTask
from agents.base_agent import BaseAgent


class OrderProcessingAgent(BaseAgent):
    """Handles order intake and validation."""

    def get_capabilities(self) -> List[str]:
        return ["order_processing"]

    async def process_task(self, task: AgentTask) -> Dict[str, Any]:
        """Process order."""
        order_id = task.payload.get("order_id")
        await asyncio.sleep(0.1)
        return {
            "task_id": task.task_id,
            "order_id": order_id,
            "status": "validated",
            "message": f"Order {order_id} validated successfully",
        }


class QualityCheckAgent(BaseAgent):
    """Performs quality checks."""

    def get_capabilities(self) -> List[str]:
        return ["quality_check"]

    async def process_task(self, task: AgentTask) -> Dict[str, Any]:
        """Perform quality check."""
        order_id = task.payload.get("order_id")
        await asyncio.sleep(0.15)
        return {
            "task_id": task.task_id,
            "order_id": order_id,
            "quality_passed": True,
            "defects": [],
        }


class FulfillmentAgent(BaseAgent):
    """Handles order fulfillment."""

    def get_capabilities(self) -> List[str]:
        return ["fulfillment"]

    async def process_task(self, task: AgentTask) -> Dict[str, Any]:
        """Process fulfillment."""
        order_id = task.payload.get("order_id")
        await asyncio.sleep(0.2)
        return {
            "task_id": task.task_id,
            "order_id": order_id,
            "tracking_number": f"TRACK-{order_id}-123",
            "estimated_delivery": "2024-03-20",
        }


class NotificationAgent(BaseAgent):
    """Sends customer notifications."""

    def get_capabilities(self) -> List[str]:
        return ["notification"]

    async def process_task(self, task: AgentTask) -> Dict[str, Any]:
        """Send notification."""
        order_id = task.payload.get("order_id")
        customer_email = task.payload.get("customer_email")
        await asyncio.sleep(0.05)
        return {
            "task_id": task.task_id,
            "order_id": order_id,
            "notification_sent_to": customer_email,
            "timestamp": "2024-02-20T10:30:00Z",
        }


async def main() -> None:
    """Run manufacturing workflow example."""
    print("=== Manufacturing Workflow Example ===\n")

    # Initialize engine
    engine = OrchestrationEngine(
        config={
            "max_workers": 4,
            "redis_url": "redis://localhost:6379",
            "log_level": "INFO",
        }
    )

    # Register agents
    agents = [
        OrderProcessingAgent("order-processor"),
        QualityCheckAgent("quality-checker"),
        FulfillmentAgent("fulfillment"),
        NotificationAgent("notifier"),
    ]

    for agent in agents:
        await engine.register_agent(agent)

    print(f"Registered {len(agents)} agents\n")

    # Submit order processing tasks
    orders = [
        {"order_id": "ORD-001", "customer_id": "CUST-001", "items": ["ITEM-A", "ITEM-B"]},
        {"order_id": "ORD-002", "customer_id": "CUST-002", "items": ["ITEM-C"]},
        {"order_id": "ORD-003", "customer_id": "CUST-003", "items": ["ITEM-A", "ITEM-D"]},
    ]

    print("Submitting orders for processing...\n")

    for order in orders:
        task_id = await engine.submit_task(
            task_type="order_processing",
            payload=order,
            priority=1,
        )
        print(f"Submitted order processing task: {task_id}")

    # Give tasks time to process
    await asyncio.sleep(2)

    # Check task statuses
    print("\nTask Status Summary:")
    print("-" * 50)

    for task_id, task in engine.tasks.items():
        status = task.status.value
        print(f"Task {task_id[:8]}... Status: {status:12} Type: {task.task_type}")

    # Display agent status
    print("\nAgent Status Summary:")
    print("-" * 50)

    for agent in agents:
        status = agent.get_status()
        print(f"\n{agent.name}:")
        print(f"  Processed: {status['total_tasks_processed']}")
        print(f"  Successful: {status['successful_tasks']}")
        print(f"  Failed: {status['failed_tasks']}")
        if status['total_tasks_processed'] > 0:
            success_rate = (
                status['successful_tasks'] / status['total_tasks_processed'] * 100
            )
            print(f"  Success Rate: {success_rate:.1f}%")

    # Shutdown
    await engine.shutdown()
    print("\n✓ Workflow completed and engine shutdown")


if __name__ == "__main__":
    asyncio.run(main())
