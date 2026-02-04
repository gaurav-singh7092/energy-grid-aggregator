"""HTTP client for EnergyGrid API."""

import time
import logging
import requests
from typing import List, Dict, Any

from .config import APIConfig
from .signature import SignatureGenerator
from .rate_limiter import RateLimiter

logger = logging.getLogger(__name__)


class EnergyGridAPIClient:
    """
    Handles all communication with the EnergyGrid API.
    Takes care of signing, rate limiting, and retries internally.
    """
    
    def __init__(self, config: APIConfig = None):
        self.config = config or APIConfig()
        self._signer = SignatureGenerator(self.config.token)
        self._rate_limiter = RateLimiter(self.config.rate_limit_seconds)
        self._session = requests.Session()
    
    def _build_headers(self) -> Dict[str, str]:
        """Fresh headers with new timestamp/signature."""
        timestamp = str(int(time.time() * 1000))
        signature = self._signer.generate(self.config.endpoint, timestamp)
        return {
            "Content-Type": "application/json",
            "timestamp": timestamp,
            "signature": signature
        }
    
    def fetch_device_data(self, serial_numbers: List[str]) -> Dict[str, Any]:
        """Fetch data for a batch of devices (max 10)."""
        if len(serial_numbers) > self.config.batch_size:
            raise ValueError(f"Batch too large: {len(serial_numbers)} > {self.config.batch_size}")
        
        return self._request_with_retry(serial_numbers)
    
    def _request_with_retry(self, serial_numbers: List[str]) -> Dict[str, Any]:
        """Make request with retries on failure."""
        url = self.config.full_url
        payload = {"sn_list": serial_numbers}
        
        for attempt in range(self.config.max_retries):
            try:
                self._rate_limiter.wait_if_needed()
                headers = self._build_headers()
                
                resp = self._session.post(
                    url, json=payload, headers=headers,
                    timeout=self.config.request_timeout
                )
                
                # Rate limited - back off and retry
                if resp.status_code == 429:
                    wait = self.config.retry_backoff ** attempt
                    logger.warning(f"429 rate limited, waiting {wait}s...")
                    time.sleep(wait)
                    continue
                
                # Auth failed - don't retry
                if resp.status_code == 401:
                    raise requests.RequestException(f"Auth failed: {resp.json()}")
                
                resp.raise_for_status()
                return resp.json()
                
            except requests.Timeout:
                logger.warning(f"Timeout (attempt {attempt + 1})")
                if attempt < self.config.max_retries - 1:
                    time.sleep(self.config.retry_backoff ** attempt)
                else:
                    raise
                    
            except requests.ConnectionError as e:
                logger.warning(f"Connection error: {e}")
                if attempt < self.config.max_retries - 1:
                    time.sleep(self.config.retry_backoff ** attempt)
                else:
                    raise
        
        raise requests.RequestException(f"Failed after {self.config.max_retries} attempts")
    
    def close(self):
        self._session.close()
    
    def __enter__(self):
        return self
    
    def __exit__(self, *args):
        self.close()
