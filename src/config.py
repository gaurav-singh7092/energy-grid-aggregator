"""Configuration settings for the EnergyGrid client."""

from dataclasses import dataclass


@dataclass
class APIConfig:
    """API connection settings."""
    base_url: str = "http://localhost:3000"
    endpoint: str = "/device/real/query"
    token: str = "interview_token_123"
    batch_size: int = 10
    rate_limit_seconds: float = 1.05  # slightly > 1s for safety
    max_retries: int = 3
    retry_backoff: float = 2.0
    request_timeout: int = 10
    
    @property
    def full_url(self) -> str:
        return f"{self.base_url}{self.endpoint}"


DEFAULT_CONFIG = APIConfig()
TOTAL_DEVICES = 500
