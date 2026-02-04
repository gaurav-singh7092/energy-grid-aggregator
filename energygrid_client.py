"""
EnergyGrid Data Aggregator Client

"""

import hashlib
import time
import requests
from typing import List, Dict, Any, Optional
from dataclasses import dataclass
from collections import defaultdict
import json
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Configuration

@dataclass
class APIConfig:
    """Configuration for the EnergyGrid API."""
    base_url: str = "http://localhost:3000"
    endpoint: str = "/device/real/query"
    token: str = "interview_token_123"
    batch_size: int = 10  # Maximum devices per request
    rate_limit_seconds: float = 1.05  # Minimum time between requests
    max_retries: int = 3  # Maximum retry attempts for failed requests
    retry_backoff: float = 2.0  # Backoff multiplier for retries


# Signature Generation

class SignatureGenerator:
    """Handles cryptographic signature generation for API requests."""
    
    def __init__(self, token: str):
        """
        Initialize the signature generator.
        
        Args:
            token: The secret token for signature generation.
        """
        self.token = token
    
    def generate(self, url: str, timestamp: str) -> str:
        """
        Generate MD5 signature for API authentication.
        
        The signature is computed as: MD5(URL + Token + Timestamp)
        
        Args:
            url: The API endpoint URL path
            timestamp: Current timestamp in milliseconds as string
            
        Returns:
            Hexadecimal MD5 hash string
        """
        # URL + Token + Timestamp
        signature_input = url + self.token + timestamp
        
        # Generate MD5 hash
        md5_hash = hashlib.md5(signature_input.encode('utf-8')).hexdigest()
        
        return md5_hash


# Rate Limiter

class RateLimiter:
    """
    Implements a strict rate limiter.
    
    Uses a simple time-based approach to ensure at least `min_interval` seconds
    between consecutive requests.
    """
    
    def __init__(self, min_interval: float = 1.0):
        """
        Initialize the rate limiter.
        
        Args:
            min_interval: Minimum time in seconds between requests.
        """
        self.min_interval = min_interval
        self.last_request_time: Optional[float] = None
    
    def wait_if_needed(self) -> None:
        """
        Wait if necessary to comply with the rate limit.
        
        This method blocks until enough time has passed since the last request.
        """
        if self.last_request_time is not None:
            elapsed = time.time() - self.last_request_time
            wait_time = self.min_interval - elapsed
            
            if wait_time > 0:
                logger.debug(f"Rate limiter: waiting {wait_time:.3f} seconds")
                time.sleep(wait_time)
        
        self.last_request_time = time.time()
    
    def reset(self) -> None:
        """Reset the rate limiter state."""
        self.last_request_time = None

# API Client

class EnergyGridAPIClient:
    """
    Client for interacting with the EnergyGrid API.
    
    Handles all HTTP communication, authentication, and error handling.
    """
    
    def __init__(self, config: APIConfig):
        """
        Initialize the API client.
        
        Args:
            config: API configuration object.
        """
        self.config = config
        self.signature_generator = SignatureGenerator(config.token)
        self.rate_limiter = RateLimiter(config.rate_limit_seconds)
        self.session = requests.Session()
    
    def _build_headers(self) -> Dict[str, str]:
        """
        Build request headers with authentication.
        
        Returns:
            Dictionary of headers including timestamp and signature.
        """
        timestamp = str(int(time.time() * 1000))  # Current time in milliseconds
        signature = self.signature_generator.generate(
            self.config.endpoint, 
            timestamp
        )
        
        return {
            "Content-Type": "application/json",
            "timestamp": timestamp,
            "signature": signature
        }
    
    def fetch_device_data(self, serial_numbers: List[str]) -> Dict[str, Any]:
        """
        Fetch telemetry data for a batch of devices.
        
        Args:
            serial_numbers: List of device serial numbers (max 10).
            
        Returns:
            API response data.
            
        Raises:
            ValueError: If batch size exceeds limit.
            requests.RequestException: For network errors after retries.
        """
        if len(serial_numbers) > self.config.batch_size:
            raise ValueError(
                f"Batch size {len(serial_numbers)} exceeds limit of "
                f"{self.config.batch_size}"
            )
        
        url = f"{self.config.base_url}{self.config.endpoint}"
        payload = {"sn_list": serial_numbers}
        
        # Implement retry logic with exponential backoff
        for attempt in range(self.config.max_retries):
            try:
                # Rate limiting
                self.rate_limiter.wait_if_needed()
                
                # Build headers for each attempt
                headers = self._build_headers()
                
                response = self.session.post(
                    url, 
                    json=payload, 
                    headers=headers,
                    timeout=10
                )
                
                # Handle rate limit exceeded (429)
                if response.status_code == 429:
                    wait_time = self.config.retry_backoff ** attempt
                    logger.warning(
                        f"Rate limit hit (429). Retrying in {wait_time}s "
                        f"(attempt {attempt + 1}/{self.config.max_retries})"
                    )
                    time.sleep(wait_time)
                    continue
                
                # Handle authentication errors
                if response.status_code == 401:
                    logger.error(f"Authentication failed: {response.json()}")
                    raise requests.RequestException("Authentication failed")
                
                # Handle other errors
                response.raise_for_status()
                
                return response.json()
                
            except requests.Timeout:
                logger.warning(
                    f"Request timeout (attempt {attempt + 1}/{self.config.max_retries})"
                )
                if attempt < self.config.max_retries - 1:
                    time.sleep(self.config.retry_backoff ** attempt)
                    continue
                raise
                
            except requests.ConnectionError as e:
                logger.warning(
                    f"Connection error (attempt {attempt + 1}/{self.config.max_retries}): {e}"
                )
                if attempt < self.config.max_retries - 1:
                    time.sleep(self.config.retry_backoff ** attempt)
                    continue
                raise
        
        raise requests.RequestException(
            f"Failed after {self.config.max_retries} attempts"
        )
    
    def close(self) -> None:
        """Close the HTTP session."""
        self.session.close()

# Data Aggregator

class DeviceDataAggregator:
    """
    Aggregates device telemetry data from the EnergyGrid API.
    
    Handles batch processing, progress tracking, and result aggregation.
    """
    
    def __init__(self, api_client: EnergyGridAPIClient):
        """
        Initialize the aggregator.
        
        Args:
            api_client: Configured API client instance.
        """
        self.api_client = api_client
        self.results: List[Dict[str, Any]] = []
        self.errors: List[Dict[str, Any]] = []
    
    @staticmethod
    def generate_serial_numbers(count: int = 500) -> List[str]:
        """
        Generate a list of dummy serial numbers.
        
        Args:
            count: Number of serial numbers to generate (default: 500).
            
        Returns:
            List of serial numbers in format "SN-XXX".
        """
        return [f"SN-{i:03d}" for i in range(count)]
    
    @staticmethod
    def create_batches(items: List[str], batch_size: int) -> List[List[str]]:
        """
        Split a list into batches of specified size.
        
        Args:
            items: List of items to batch.
            batch_size: Maximum items per batch.
            
        Returns:
            List of batches.
        """
        return [
            items[i:i + batch_size] 
            for i in range(0, len(items), batch_size)
        ]
    
    def fetch_all_devices(self, serial_numbers: List[str]) -> Dict[str, Any]:
        """
        Fetch telemetry data for all devices with progress tracking.
        
        Args:
            serial_numbers: List of all device serial numbers.
            
        Returns:
            Aggregated report containing all device data and statistics.
        """
        batch_size = self.api_client.config.batch_size
        batches = self.create_batches(serial_numbers, batch_size)
        total_batches = len(batches)
        
        logger.info(
            f"Starting data fetch: {len(serial_numbers)} devices in "
            f"{total_batches} batches"
        )
        logger.info(
            f"Estimated time: ~{total_batches} seconds "
            f"(1 request/second rate limit)"
        )
        
        start_time = time.time()
        
        for i, batch in enumerate(batches, 1):
            try:
                logger.info(
                    f"Processing batch {i}/{total_batches} "
                    f"({len(batch)} devices: {batch[0]} to {batch[-1]})"
                )
                
                response = self.api_client.fetch_device_data(batch)
                
                if "data" in response:
                    self.results.extend(response["data"])
                    logger.debug(f"Batch {i} successful: {len(response['data'])} devices")
                else:
                    logger.warning(f"Batch {i} returned unexpected format: {response}")
                    
            except Exception as e:
                logger.error(f"Batch {i} failed: {e}")
                self.errors.append({
                    "batch_number": i,
                    "serial_numbers": batch,
                    "error": str(e)
                })
        
        elapsed_time = time.time() - start_time
        
        # Generate aggregated report
        return self._generate_report(serial_numbers, elapsed_time)
    
    def _generate_report(
        self, 
        requested_serial_numbers: List[str], 
        elapsed_time: float
    ) -> Dict[str, Any]:
        """
        Generate an aggregated report of all fetched data.
        
        Args:
            requested_serial_numbers: Original list of requested devices.
            elapsed_time: Total time taken for the fetch operation.
            
        Returns:
            Comprehensive report dictionary.
        """
        # Calculate statistics
        status_counts = defaultdict(int)
        total_power = 0.0
        
        for device in self.results:
            status_counts[device.get("status", "Unknown")] += 1
            power_str = device.get("power", "0 kW").replace(" kW", "")
            try:
                total_power += float(power_str)
            except ValueError:
                pass
        
        report = {
            "summary": {
                "total_devices_requested": len(requested_serial_numbers),
                "total_devices_fetched": len(self.results),
                "failed_batches": len(self.errors),
                "success_rate": f"{(len(self.results) / len(requested_serial_numbers) * 100):.1f}%",
                "elapsed_time_seconds": round(elapsed_time, 2),
                "average_request_time": round(elapsed_time / max(1, len(requested_serial_numbers) // 10), 2)
            },
            "statistics": {
                "status_breakdown": dict(status_counts),
                "total_power_kw": round(total_power, 2),
                "average_power_kw": round(total_power / max(1, len(self.results)), 2)
            },
            "devices": self.results,
            "errors": self.errors if self.errors else None
        }
        
        return report

# Main Execution

def main():
    """Main entry point for the EnergyGrid Data Aggregator."""
    
    print("=" * 60)
    print("  EnergyGrid Data Aggregator")
    print("  Fetching telemetry from 500 solar inverters")
    print("=" * 60)
    print()
    
    # Initialize configuration
    config = APIConfig()
    
    api_client = EnergyGridAPIClient(config)
    
    try:
        # Initialize aggregator
        aggregator = DeviceDataAggregator(api_client)
        
        # Generate 500 serial numbers (SN-000 to SN-499)
        serial_numbers = aggregator.generate_serial_numbers(500)
        logger.info(f"Generated {len(serial_numbers)} serial numbers")
        
        # Fetch all device data
        report = aggregator.fetch_all_devices(serial_numbers)
        
        # Display summary
        print()
        print("=" * 60)
        print("  AGGREGATION COMPLETE")
        print("=" * 60)
        print()
        print("Summary:")
        print(f"  • Devices Requested: {report['summary']['total_devices_requested']}")
        print(f"  • Devices Fetched:   {report['summary']['total_devices_fetched']}")
        print(f"  • Success Rate:      {report['summary']['success_rate']}")
        print(f"  • Total Time:        {report['summary']['elapsed_time_seconds']}s")
        print()
        print("Statistics:")
        print(f"  • Status Breakdown:  {report['statistics']['status_breakdown']}")
        print(f"  • Total Power:       {report['statistics']['total_power_kw']} kW")
        print(f"  • Average Power:     {report['statistics']['average_power_kw']} kW")
        
        if report.get('errors'):
            print()
            print(f"Errors: {len(report['errors'])} batch(es) failed")
            for error in report['errors']:
                print(f"  • Batch {error['batch_number']}: {error['error']}")
        
        # Save report to file
        output_file = "aggregation_report.json"
        with open(output_file, 'w') as f:
            json.dump(report, f, indent=2)
        print()
        print(f"Full report saved to: {output_file}")
        
        return report
        
    except requests.ConnectionError:
        logger.error(
            "Could not connect to the API server. "
            "Please ensure the mock server is running on http://localhost:3000"
        )
        print()
        print("ERROR: Could not connect to the API server.")
        print("Please start the mock server first:")
        print("  1. npm install")
        print("  2. npm start")
        return None
        
    finally:
        api_client.close()


if __name__ == "__main__":
    main()
