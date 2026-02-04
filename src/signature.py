"""
MD5 signature generation for API authentication.
Formula: MD5(URL + Token + Timestamp)
"""

import hashlib
import time
from typing import Tuple, Dict


class SignatureGenerator:
    """Generates MD5 signatures for API requests."""
    
    def __init__(self, token: str):
        self.token = token
    
    def generate(self, url: str, timestamp: str) -> str:
        """Generate MD5(URL + Token + Timestamp)."""
        data = url + self.token + timestamp
        return hashlib.md5(data.encode('utf-8')).hexdigest()
    
    def generate_with_timestamp(self, url: str) -> Tuple[str, str]:
        """Generate signature with current timestamp (ms)."""
        timestamp = str(int(time.time() * 1000))
        return self.generate(url, timestamp), timestamp


def create_auth_headers(url: str, token: str) -> Dict[str, str]:
    """Build headers with timestamp and signature."""
    gen = SignatureGenerator(token)
    sig, ts = gen.generate_with_timestamp(url)
    return {
        "Content-Type": "application/json",
        "timestamp": ts,
        "signature": sig
    }
