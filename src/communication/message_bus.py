"""Async message bus for inter-agent communication."""

from typing import Dict, List, Callable, Any, Optional
import asyncio
import structlog
from dataclasses import dataclass
from datetime import datetime
import uuid

logger = structlog.get_logger()


@dataclass
class Message:
    """Represents a message on the message bus."""

    message_id: str
    topic: str
    sender: str
    payload: Dict[str, Any]
    created_at: datetime
    priority: int = 0

    def __lt__(self, other: "Message") -> bool:
        """Support priority queue ordering."""
        return self.priority > other.priority  # Reverse for max-heap


class MessageBus:
    """Async pub/sub message bus for agent communication.

    Enables agents to:
    - Publish events and data
    - Subscribe to topics
    - Coordinate asynchronously
    """

    def __init__(self) -> None:
        """Initialize the message bus."""
        self.subscribers: Dict[str, List[Callable]] = {}
        self.message_queue: asyncio.PriorityQueue = asyncio.PriorityQueue()
        self.running = False
        self.published_count = 0
        self.delivered_count = 0

        logger.info("message_bus_initialized")

    async def subscribe(
        self,
        topic: str,
        handler: Callable[[Message], Any],
    ) -> str:
        """Subscribe to a topic.

        Args:
            topic: Topic to subscribe to.
            handler: Async handler function for messages.

        Returns:
            Subscription ID.
        """
        if topic not in self.subscribers:
            self.subscribers[topic] = []

        self.subscribers[topic].append(handler)
        sub_id = f"sub-{uuid.uuid4()}"

        logger.info(
            "topic_subscribed",
            topic=topic,
            subscription_id=sub_id,
            total_subscribers=len(self.subscribers[topic]),
        )

        return sub_id

    async def unsubscribe(self, topic: str, handler: Callable) -> None:
        """Unsubscribe from a topic.

        Args:
            topic: Topic to unsubscribe from.
            handler: Handler to remove.
        """
        if topic in self.subscribers:
            try:
                self.subscribers[topic].remove(handler)
                logger.info("topic_unsubscribed", topic=topic)
            except ValueError:
                pass

    async def publish(
        self,
        topic: str,
        sender: str,
        payload: Dict[str, Any],
        priority: int = 0,
    ) -> str:
        """Publish a message to a topic.

        Args:
            topic: Topic to publish to.
            sender: Sender agent name.
            payload: Message payload.
            priority: Message priority.

        Returns:
            Message ID.
        """
        message_id = str(uuid.uuid4())
        message = Message(
            message_id=message_id,
            topic=topic,
            sender=sender,
            payload=payload,
            created_at=datetime.utcnow(),
            priority=priority,
        )

        await self.message_queue.put(message)
        self.published_count += 1

        logger.info(
            "message_published",
            message_id=message_id,
            topic=topic,
            sender=sender,
            priority=priority,
        )

        return message_id

    async def start(self) -> None:
        """Start the message bus processor."""
        self.running = True
        logger.info("message_bus_started")

        while self.running:
            try:
                message = await asyncio.wait_for(
                    self.message_queue.get(),
                    timeout=1.0
                )
                await self._deliver_message(message)
            except asyncio.TimeoutError:
                continue
            except Exception as e:
                logger.error("message_bus_error", error=str(e))

    async def _deliver_message(self, message: Message) -> None:
        """Deliver message to all subscribers.

        Args:
            message: Message to deliver.
        """
        handlers = self.subscribers.get(message.topic, [])

        if not handlers:
            logger.warn(
                "no_subscribers_for_topic",
                topic=message.topic,
                message_id=message.message_id,
            )
            return

        # Deliver to all subscribers in parallel
        tasks = [
            self._safe_call_handler(handler, message)
            for handler in handlers
        ]
        await asyncio.gather(*tasks, return_exceptions=True)

        self.delivered_count += 1
        logger.info(
            "message_delivered",
            message_id=message.message_id,
            topic=message.topic,
            subscriber_count=len(handlers),
        )

    async def _safe_call_handler(
        self,
        handler: Callable,
        message: Message,
    ) -> None:
        """Safely call a message handler.

        Args:
            handler: Handler function.
            message: Message to handle.
        """
        try:
            if asyncio.iscoroutinefunction(handler):
                await handler(message)
            else:
                handler(message)
        except Exception as e:
            logger.error(
                "handler_error",
                topic=message.topic,
                error=str(e),
            )

    async def stop(self) -> None:
        """Stop the message bus."""
        self.running = False
        logger.info(
            "message_bus_stopped",
            published_count=self.published_count,
            delivered_count=self.delivered_count,
        )

    async def get_stats(self) -> Dict[str, Any]:
        """Get message bus statistics.

        Returns:
            Dictionary with bus stats.
        """
        total_topics = len(self.subscribers)
        total_subscribers = sum(len(h) for h in self.subscribers.values())

        return {
            "total_topics": total_topics,
            "total_subscribers": total_subscribers,
            "published_count": self.published_count,
            "delivered_count": self.delivered_count,
            "queue_size": self.message_queue.qsize(),
        }
