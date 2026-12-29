"""Common channel adapter interface for WhatsApp, Email, and future channels."""
import threading
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class IncomingMessage:
    company_id: str
    channel: str
    external_id: str
    text: str
    message_id: str
    image_ref: str | None = None
    timestamp: float = field(default_factory=time.time)


class ChannelAdapter(ABC):
    @abstractmethod
    def receive(self, raw) -> list[IncomingMessage]:
        """Parse raw channel payload into normalized IncomingMessage items."""

    @abstractmethod
    def send(self, company: dict, customer_external_id: str, text: str) -> bool:
        """Send a text message to the customer on this channel."""


_seen_lock = threading.Lock()
_seen_ids: dict[str, float] = {}


def is_duplicate_message(message_id: str, ttl_seconds: int = 3600) -> bool:
    """Return True if message_id was already seen within ttl_seconds."""
    if not message_id:
        return False
    now = time.monotonic()
    with _seen_lock:
        expired = [k for k, ts in _seen_ids.items() if now - ts > ttl_seconds]
        for k in expired:
            del _seen_ids[k]
        if message_id in _seen_ids:
            return True
        _seen_ids[message_id] = now
        return False


def clear_seen_messages() -> None:
    with _seen_lock:
        _seen_ids.clear()
