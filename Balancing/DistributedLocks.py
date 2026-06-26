import asyncio
import time
from typing import Optional
import redis.asyncio as aioredis

class DistributedLocks:
    def __init__(self, redis_client: aioredis.Redis, ttl_ms: int = 5000):
        self.redis = redis_client
        self.ttl_ms = ttl_ms

    async def acquire(self, lock_id: str, value: str) -> bool:
        lock_key = f"lock:{lock_id}"
        try:
            return bool(
                await self.redis.set(
                    name=lock_key,
                    value=value,
                    px=self.ttl_ms,
                    nx=True
                )
            )
        except Exception:
            return False

    async def release(self, lock_id: str, value: str) -> bool:
        lock_key = f"lock:{lock_id}"
        script = """
            if redis.call('get', KEYS[1]) == ARGV[1] then
                return redis.call('del', KEYS[1])
            else
                return 0
            end
        """
        try:
            return bool(
                await self.redis.eval(
                    script,
                    1,
                    lock_key,
                    value
                )
            )
        except Exception:
            return False
