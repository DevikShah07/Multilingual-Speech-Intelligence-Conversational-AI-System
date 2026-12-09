from slowapi import Limiter
from slowapi.util import get_remote_address

from app.core.config import get_settings

# shortcut: in-memory per-process limits, move to a Redis storage_uri when running several API replicas
limiter = Limiter(key_func=get_remote_address, default_limits=[get_settings().rate_limit])
