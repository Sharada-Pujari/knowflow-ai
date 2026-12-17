"""Per-IP request limits. Redis is used when REDIS_URL is set."""

import time

from app.core.config import get_settings


class MemoryRateLimiter:
    def __init__(self) -> None:
        self.events: dict[str, list[float]] = {}

    def allow(self, key: str, limit: int, window_seconds: int = 60) -> bool:
        now = time.monotonic()
        recent = [stamp for stamp in self.events.get(key, []) if now - stamp < window_seconds]
        if len(recent) >= limit:
            self.events[key] = recent
            return False
        recent.append(now)
        self.events[key] = recent
        return True

    def reset(self) -> None:
        self.events.clear()


class RedisRateLimiter:
    def __init__(self, url: str) -> None:
        import redis

        self.redis = redis.Redis.from_url(url)
        self.fallback = MemoryRateLimiter()

    def allow(self, key: str, limit: int, window_seconds: int = 60) -> bool:
        now = time.time()
        redis_key = f"knowflow:rate:{key}"
        try:
            pipe = self.redis.pipeline()
            pipe.zremrangebyscore(redis_key, 0, now - window_seconds)
            pipe.zadd(redis_key, {f"{now}:{time.monotonic_ns()}": now})
            pipe.zcard(redis_key)
            pipe.expire(redis_key, window_seconds)
            _, _, count, _ = pipe.execute()
        except Exception:
            return self.fallback.allow(key, limit, window_seconds)
        return int(count) <= limit

    def reset(self) -> None:
        self.fallback.reset()


limiter: MemoryRateLimiter | RedisRateLimiter = MemoryRateLimiter()


def configure_limiter() -> None:
    global limiter
    settings = get_settings()
    if settings.redis_url:
        limiter = RedisRateLimiter(settings.redis_url)
    else:
        limiter = MemoryRateLimiter()


def reset_limiter() -> None:
    configure_limiter()
    limiter.reset()
