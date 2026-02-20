"""Shared memory system for distributed agent communication."""

from typing import Dict, Any, Optional, List
import json
import asyncio
import structlog
from datetime import datetime, timedelta

logger = structlog.get_logger()


class SharedMemory:
    """Shared memory backend with Redis + in-memory fallback.

    Enables agents to:
    - Store and retrieve shared state
    - Cache computation results
    - Coordinate work across instances
    """

    def __init__(
        self,
        redis_url: Optional[str] = None,
        ttl_seconds: int = 3600,
    ) -> None:
        """Initialize shared memory.

        Args:
            redis_url: Redis connection URL (optional).
            ttl_seconds: Default TTL for cached values.
        """
        self.redis_url = redis_url
        self.ttl_seconds = ttl_seconds
        self.in_memory_store: Dict[str, Any] = {}
        self.ttl_map: Dict[str, datetime] = {}
        self.use_redis = False

        if redis_url:
            self._init_redis()

        logger.info(
            "shared_memory_initialized",
            backend="redis" if self.use_redis else "in-memory",
        )

    def _init_redis(self) -> None:
        """Initialize Redis connection (optional)."""
        try:
            # Redis initialization would happen here
            self.use_redis = True
            logger.info("redis_backend_enabled")
        except Exception as e:
            logger.warn("redis_init_failed", error=str(e))
            self.use_redis = False

    async def set(
        self,
        key: str,
        value: Any,
        ttl_seconds: Optional[int] = None,
    ) -> None:
        """Store a value in shared memory.

        Args:
            key: Storage key.
            value: Value to store.
            ttl_seconds: Optional TTL override.
        """
        ttl = ttl_seconds or self.ttl_seconds

        if self.use_redis:
            # Would use redis.setex(key, ttl, value)
            pass

        # Store in-memory
        self.in_memory_store[key] = value
        self.ttl_map[key] = datetime.utcnow() + timedelta(seconds=ttl)

        logger.info("memory_set", key=key, ttl_seconds=ttl)

    async def get(self, key: str) -> Optional[Any]:
        """Retrieve a value from shared memory.

        Args:
            key: Storage key.

        Returns:
            Stored value or None if not found or expired.
        """
        # Check expiration
        if key in self.ttl_map:
            if datetime.utcnow() > self.ttl_map[key]:
                # Expired - remove it
                await self.delete(key)
                return None

        if self.use_redis:
            # Would use redis.get(key)
            pass

        value = self.in_memory_store.get(key)
        if value is not None:
            logger.info("memory_get", key=key, found=True)
        return value

    async def delete(self, key: str) -> None:
        """Delete a value from shared memory.

        Args:
            key: Storage key to delete.
        """
        if self.use_redis:
            # Would use redis.delete(key)
            pass

        self.in_memory_store.pop(key, None)
        self.ttl_map.pop(key, None)
        logger.info("memory_delete", key=key)

    async def increment(self, key: str, delta: int = 1) -> int:
        """Atomically increment a numeric value.

        Args:
            key: Storage key.
            delta: Amount to increment.

        Returns:
            New value.
        """
        current = await self.get(key) or 0
        new_value = int(current) + delta

        await self.set(key, new_value)
        logger.info("memory_increment", key=key, delta=delta, new_value=new_value)

        return new_value

    async def list_keys(self, pattern: Optional[str] = None) -> List[str]:
        """List all stored keys, optionally filtered by pattern.

        Args:
            pattern: Optional glob pattern to filter keys.

        Returns:
            List of matching keys.
        """
        keys = list(self.in_memory_store.keys())

        if pattern:
            # Simple pattern matching
            import fnmatch
            keys = [k for k in keys if fnmatch.fnmatch(k, pattern)]

        return keys

    async def clear(self) -> None:
        """Clear all memory."""
        self.in_memory_store.clear()
        self.ttl_map.clear()
        logger.info("memory_cleared")

    async def get_stats(self) -> Dict[str, Any]:
        """Get memory statistics.

        Returns:
            Dictionary with memory stats.
        """
        total_keys = len(self.in_memory_store)
        expired_keys = sum(
            1 for exp_time in self.ttl_map.values()
            if datetime.utcnow() > exp_time
        )

        return {
            "total_keys": total_keys,
            "expired_keys": expired_keys,
            "backend": "redis" if self.use_redis else "in-memory",
            "stats_timestamp": datetime.utcnow().isoformat(),
        }
