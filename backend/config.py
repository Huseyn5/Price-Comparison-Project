"""Settings. Every value can be overridden with an environment variable."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATABASE = Path(os.environ.get("PC_DATABASE", BASE_DIR / "pricecompare.db"))
IMAGE_DIR = Path(os.environ.get("PC_IMAGE_DIR", BASE_DIR / "images_cache"))

HOST = os.environ.get("PC_HOST", "127.0.0.1")
PORT = int(os.environ.get("PC_PORT", "5000"))
CORS_ORIGINS = os.environ.get(
    "PC_CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000"
).split(",")

# Admin endpoints are switched off until a token is set.
ADMIN_TOKEN = os.environ.get("PC_ADMIN_TOKEN", "")

USER_AGENT = os.environ.get(
    "PC_USER_AGENT", "PriceCompareBot/1.0 (personal price comparison project)"
)
REQUEST_DELAY = float(os.environ.get("PC_REQUEST_DELAY", "4"))  # seconds, per store
REQUEST_TIMEOUT = 25

HOUR = 3600
SEARCH_FRESH = 1 * HOUR       # a search or product view refreshes prices older than this
POPULAR_FRESH = 6 * HOUR      # products people looked at in the last week
DEFAULT_FRESH = 24 * HOUR     # everything else
INDEX_FRESH = 24 * HOUR       # store sitemaps
BLOCK_PAUSE = 6 * HOUR        # leave a store alone after it refuses us

SEARCH_URLS_PER_STORE = 4
SEED_PER_CATEGORY = int(os.environ.get("PC_SEED_PER_CATEGORY", "40"))  # per store
MAX_PENDING_JOBS = 50
