import os
from dotenv import load_dotenv

load_dotenv()

ENV = os.getenv("ENV", "development").lower()
ENABLE_EMAIL_POLLER = os.getenv("ENABLE_EMAIL_POLLER", "false").lower() == "true"

# LLM provider config (read only from environment)
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
CEREBRAS_API_KEY = os.getenv("CEREBRAS_API_KEY", "")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
FAST_MODEL = os.getenv("FAST_MODEL", "llama-3.1-8b-instant")
SMART_MODEL = os.getenv("SMART_MODEL", "openai/gpt-oss-120b")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
MAX_LLM_CALLS_PER_MESSAGE = int(os.getenv("MAX_LLM_CALLS_PER_MESSAGE", "4"))

# WhatsApp config
WA_VERIFY_TOKEN = os.getenv("WA_VERIFY_TOKEN", "")
WA_APP_SECRET = os.getenv("WA_APP_SECRET", "")

# Security & Auth secrets (must be set in environment)
API_KEY_PEPPER = os.getenv("API_KEY_PEPPER", "")
SECRETS_ENCRYPTION_KEY = os.getenv("SECRETS_ENCRYPTION_KEY", "")
JWT_SECRET = os.getenv("JWT_SECRET", "")
JWT_ALGORITHM = "HS256"
JWT_ACCESS_MINUTES = int(os.getenv("JWT_ACCESS_MINUTES", "15"))
JWT_REFRESH_DAYS = int(os.getenv("JWT_REFRESH_DAYS", "14"))
LOGIN_LOCKOUT_THRESHOLD = int(os.getenv("LOGIN_LOCKOUT_THRESHOLD", "5"))
LOGIN_LOCKOUT_MINUTES = int(os.getenv("LOGIN_LOCKOUT_MINUTES", "15"))
PASSWORD_MIN_LENGTH = int(os.getenv("PASSWORD_MIN_LENGTH", "10"))
INVITE_EXPIRE_HOURS = int(os.getenv("INVITE_EXPIRE_HOURS", "48"))
RESET_TOKEN_EXPIRE_MINUTES = int(os.getenv("RESET_TOKEN_EXPIRE_MINUTES", "30"))

# CORS allow-list (comma-separated origins, default empty)
_cors_raw = os.getenv("CORS_ORIGINS", "")
CORS_ORIGINS = [o.strip() for o in _cors_raw.split(",") if o.strip()]

# Storage & DB
DATA_DIR = os.getenv("DATA_DIR", "data")
UPLOAD_DIR = os.getenv("UPLOAD_DIR", os.path.join(DATA_DIR, "uploads"))
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    f"sqlite:///{os.path.join(DATA_DIR, 'support.db').replace(os.sep, '/')}",
)

# Embeddings
FACT_EVERY = int(os.getenv("FACT_EVERY", "6"))
EMBED_MODEL = os.getenv("EMBED_MODEL", "BAAI/bge-small-en-v1.5")
EMBED_DIM = int(os.getenv("EMBED_DIM", "384"))

# Limits
MAX_BODY_BYTES = int(os.getenv("MAX_BODY_BYTES", str(1 * 1024 * 1024)))
MAX_UPLOAD_BYTES = int(os.getenv("MAX_UPLOAD_BYTES", str(20 * 1024 * 1024)))
MAX_PDF_PAGES = int(os.getenv("MAX_PDF_PAGES", "300"))
MAX_TEXT_CHARS = int(os.getenv("MAX_TEXT_CHARS", "2000000"))

RATE_LIMIT_IP_PER_MIN = int(os.getenv("RATE_LIMIT_IP_PER_MIN", "30"))
RATE_LIMIT_COMPANY_PER_MIN = int(os.getenv("RATE_LIMIT_COMPANY_PER_MIN", "60"))
RATE_LIMIT_CUSTOMER_PER_MIN = int(os.getenv("RATE_LIMIT_CUSTOMER_PER_MIN", "10"))
DEFAULT_DAILY_TOKEN_BUDGET = int(os.getenv("DEFAULT_DAILY_TOKEN_BUDGET", "50000"))
COMPANY_CACHE_TTL_SECONDS = int(os.getenv("COMPANY_CACHE_TTL_SECONDS", "30"))
