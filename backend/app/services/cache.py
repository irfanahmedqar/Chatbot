from __future__ import annotations

import hashlib
import json
from typing import Any

import redis.asyncio as redis

from app.core.config import get_settings


class RedisCache:
    def __init__(self) -> None:
        self.settings = get_settings()
        self._client: redis.Redis | None = None

    async def connect(self) -> None:
        if self._client is None:
            self._client = redis.from_url(self.settings.redis_url, decode_responses=True)

    async def get_cv_parse(self, cv_hash: str) -> dict[str, Any] | None:
        await self.connect()
        assert self._client
        data = await self._client.get(f"cv_parse:{cv_hash}")
        return json.loads(data) if data else None

    async def set_cv_parse(self, cv_hash: str, profile: dict[str, Any], ttl: int = 86400) -> None:
        await self.connect()
        assert self._client
        await self._client.setex(f"cv_parse:{cv_hash}", ttl, json.dumps(profile))

    @staticmethod
    def hash_text(text: str) -> str:
        return hashlib.sha256(text.encode()).hexdigest()[:32]
