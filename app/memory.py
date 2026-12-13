import structlog
import redis
from typing import Optional

from app.config import (
    REDIS_URL,
    MEMORY_TTL_SECONDS,
    MAX_RECENT_TOPICS,
)
from app.schemas import MemoryEntry

logger = structlog.get_logger()

# Single shared Redis client for the app
redis_client = redis.Redis.from_url(
    REDIS_URL,
    decode_responses=True,
    socket_connect_timeout=5,
    socket_timeout=5,
)

RECENT_TOPICS_KEY = "memory:recent"


def _normalize_topic(topic: str) -> str:
    return topic.strip().lower()


def _topic_key(topic: str) -> str:
    return f"memory:topic:{_normalize_topic(topic)}"


def save_memory(topic: str, report: str) -> bool:
    """
    Save a research report for a topic.
    Returns True on success, False on failure.
    """
    clean_topic = topic.strip()
    try:
        entry = MemoryEntry(topic=clean_topic, report=report)

        pipe = redis_client.pipeline()
        pipe.set(_topic_key(clean_topic), entry.model_dump_json(), ex=MEMORY_TTL_SECONDS)
        pipe.lrem(RECENT_TOPICS_KEY, 0, clean_topic)
        pipe.lpush(RECENT_TOPICS_KEY, clean_topic)
        pipe.ltrim(RECENT_TOPICS_KEY, 0, MAX_RECENT_TOPICS - 1)
        pipe.execute()

        logger.info("memory_saved", topic=clean_topic, ttl=MEMORY_TTL_SECONDS)
        return True

    except Exception as e:
        logger.error("memory_save_failed", topic=clean_topic, error=str(e))
        return False


def get_memory(topic: str) -> Optional[MemoryEntry]:
    """
    Fetch a previously saved report for a topic.
    Returns None if not found or on error.
    """
    clean_topic = topic.strip()
    try:
        raw = redis_client.get(_topic_key(clean_topic))
        if not raw:
            logger.info("memory_miss", topic=clean_topic)
            return None

        entry = MemoryEntry.model_validate_json(raw)
        logger.info("memory_hit", topic=clean_topic)
        return entry

    except Exception as e:
        logger.error("memory_get_failed", topic=clean_topic, error=str(e))
        return None


def get_recent_topics(limit: int = 10) -> list[str]:
    """Return the most recently researched topics."""
    if limit <= 0:
        return []
    try:
        return redis_client.lrange(RECENT_TOPICS_KEY, 0, limit - 1)
    except Exception as e:
        logger.error("memory_recent_failed", error=str(e))
        return []


def get_last_memory() -> Optional[MemoryEntry]:
    """Return the most recent memory entry, or None."""
    recent = get_recent_topics(limit=1)
    if not recent:
        return None
    return get_memory(recent[0])


def clear_memory() -> int:
    """Delete all memory entries. Returns the count of deleted keys."""
    try:
        keys = list(redis_client.scan_iter("memory:topic:*"))
        pipe = redis_client.pipeline()
        if keys:
            pipe.delete(*keys)
        pipe.delete(RECENT_TOPICS_KEY)
        pipe.execute()

        logger.info("memory_cleared", count=len(keys))
        return len(keys)
    except Exception as e:
        logger.error("memory_clear_failed", error=str(e))
        return 0