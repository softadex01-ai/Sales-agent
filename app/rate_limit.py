"""In-memory thread-safe token bucket rate limiter."""
import threading
import time

from . import config


class TokenBucketLimiter:
    """Per-key token bucket rate limiter with configurable requests per minute."""

    def __init__(self, rate_per_minute: int):
        self.capacity = max(1, int(rate_per_minute))
        self.refill_per_sec = self.capacity / 60.0
        self._lock = threading.Lock()
        self._buckets: dict[str, tuple[float, float]] = {}

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        with self._lock:
            tokens, last = self._buckets.get(key, (float(self.capacity), now))
            elapsed = max(0.0, now - last)
            tokens = min(float(self.capacity), tokens + elapsed * self.refill_per_sec)
            if tokens < 1.0:
                self._buckets[key] = (tokens, now)
                return False
            self._buckets[key] = (tokens - 1.0, now)
            return True

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()


ip_limiter = TokenBucketLimiter(config.RATE_LIMIT_IP_PER_MIN)
company_limiter = TokenBucketLimiter(config.RATE_LIMIT_COMPANY_PER_MIN)
customer_limiter = TokenBucketLimiter(config.RATE_LIMIT_CUSTOMER_PER_MIN)


def reconfigure() -> None:
    """Rebuild limiters from current config values (useful for tests)."""
    global ip_limiter, company_limiter, customer_limiter
    ip_limiter = TokenBucketLimiter(config.RATE_LIMIT_IP_PER_MIN)
    company_limiter = TokenBucketLimiter(config.RATE_LIMIT_COMPANY_PER_MIN)
    customer_limiter = TokenBucketLimiter(config.RATE_LIMIT_CUSTOMER_PER_MIN)


def reset_all() -> None:
    ip_limiter.reset()
    company_limiter.reset()
    customer_limiter.reset()
