import os
from dotenv import load_dotenv

load_dotenv()


def _get_str(key: str, default: str) -> str:
    val = os.getenv(key)
    return val.strip() if val and val.strip() else default


def _get_int(key: str, default: int) -> int:
    val = os.getenv(key)
    return int(val.strip()) if val and val.strip() else default


def _get_float(key: str, default: float) -> float:
    val = os.getenv(key)
    return float(val.strip()) if val and val.strip() else default


# ---------- API keys ----------
GROQ_API_KEY = _get_str("GROQ_API_KEY", "")
TAVILY_API_KEY = _get_str("TAVILY_API_KEY", "")

# ---------- Redis ----------
REDIS_URL = _get_str("REDIS_URL", "redis://localhost:6379/0")

# ---------- Models ----------
GROQ_MODEL = _get_str("GROQ_MODEL", "llama-3.3-70b-versatile")
GROQ_TEMPERATURE = _get_float("GROQ_TEMPERATURE", 0.3)
GROQ_MAX_TOKENS = _get_int("GROQ_MAX_TOKENS", 2000)
GROQ_TIMEOUT_SECONDS = _get_int("GROQ_TIMEOUT_SECONDS", 30)

# ---------- Search ----------
DEFAULT_SEARCH_RESULTS = _get_int("DEFAULT_SEARCH_RESULTS", 3)
MAX_SEARCH_RESULTS = _get_int("MAX_SEARCH_RESULTS", 10)
SEARCH_MAX_RETRIES = _get_int("SEARCH_MAX_RETRIES", 3)

# ---------- Reading ----------
DEFAULT_MAX_CHARS = _get_int("DEFAULT_MAX_CHARS", 8000)
MAX_ARTICLE_CHARS = _get_int("MAX_ARTICLE_CHARS", 20000)
FETCH_TIMEOUT_SECONDS = _get_int("FETCH_TIMEOUT_SECONDS", 10)
READ_MAX_RETRIES = _get_int("READ_MAX_RETRIES", 3)

# ---------- Agent ----------
AGENT_MAX_STEPS = _get_int("AGENT_MAX_STEPS", 8)
AGENT_MAX_LLM_RETRIES = _get_int("AGENT_MAX_LLM_RETRIES", 3)

# ---------- Memory ----------
MEMORY_TTL_SECONDS = _get_int("MEMORY_TTL_SECONDS", 60 * 60 * 24)
MAX_RECENT_TOPICS = _get_int("MAX_RECENT_TOPICS", 100)

# ---------- Celery task limits ----------
TASK_SOFT_TIME_LIMIT = _get_int("TASK_SOFT_TIME_LIMIT", 300)
TASK_TIME_LIMIT = _get_int("TASK_TIME_LIMIT", 360)
TASK_MAX_RETRIES = _get_int("TASK_MAX_RETRIES", 3)