"""Rate limiting to stay within 1 req/sec API limit."""

import time
import threading
import logging
from typing import Optional

logger = logging.getLogger(__name__)


class RateLimiter:
    """
    Simple time-based rate limiter.
    Tracks last request time and sleeps when needed.
    """
    
    def __init__(self, min_interval: float = 1.0):
        self.min_interval = min_interval
        self._last_request_time: Optional[float] = None
        self._lock = threading.Lock()
    
    def wait_if_needed(self) -> float:
        """Block until enough time has passed. Returns wait time."""
        with self._lock:
            wait_time = 0.0
            
            if self._last_request_time is not None:
                elapsed = time.time() - self._last_request_time
                wait_time = self.min_interval - elapsed
                
                if wait_time > 0:
                    time.sleep(wait_time)
                else:
                    wait_time = 0.0
            
            self._last_request_time = time.time()
            return wait_time
    
    def reset(self):
        with self._lock:
            self._last_request_time = None


class RetryHandler:
    """Exponential backoff retry logic."""
    
    def __init__(self, max_retries: int = 3, backoff_base: float = 2.0):
        self.max_retries = max_retries
        self.backoff_base = backoff_base
    
    def get_delay(self, attempt: int) -> float:
        """Calculate delay: 2^attempt seconds."""
        return self.backoff_base ** attempt
    
    def should_retry(self, attempt: int) -> bool:
        return attempt < self.max_retries
