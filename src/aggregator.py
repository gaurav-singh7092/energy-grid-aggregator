"""Business logic for fetching and aggregating device data."""

import logging
from typing import List, Dict, Any, Optional, Callable
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime

from .config import TOTAL_DEVICES
from .api_client import EnergyGridAPIClient

logger = logging.getLogger(__name__)


@dataclass
class AggregationResult:
    """Holds the results of a fetch operation."""
    devices: List[Dict[str, Any]] = field(default_factory=list)
    errors: List[Dict[str, Any]] = field(default_factory=list)
    total_requested: int = 0
    total_fetched: int = 0
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    
    @property
    def success_rate(self) -> float:
        if self.total_requested == 0:
            return 0.0
        return (self.total_fetched / self.total_requested) * 100
    
    @property
    def duration_seconds(self) -> float:
        if not self.start_time or not self.end_time:
            return 0.0
        return (self.end_time - self.start_time).total_seconds()


class DeviceDataAggregator:
    """Fetches device data in batches and aggregates results."""
    
    def __init__(self, api_client: EnergyGridAPIClient):
        self.api_client = api_client
        self._results: List[Dict[str, Any]] = []
        self._errors: List[Dict[str, Any]] = []
    
    @staticmethod
    def generate_serial_numbers(count: int = TOTAL_DEVICES) -> List[str]:
        """Generate SN-000 through SN-{count-1}."""
        return [f"SN-{i:03d}" for i in range(count)]
    
    @staticmethod
    def create_batches(items: List[str], batch_size: int) -> List[List[str]]:
        """Split list into chunks of batch_size."""
        return [items[i:i + batch_size] for i in range(0, len(items), batch_size)]
    
    def fetch_all_devices(
        self,
        serial_numbers: List[str],
        progress_callback: Optional[Callable[[int, int], None]] = None
    ) -> AggregationResult:
        """Fetch all devices, handling batching and rate limits."""
        self._results = []
        self._errors = []
        
        batch_size = self.api_client.config.batch_size
        batches = self.create_batches(serial_numbers, batch_size)
        total = len(batches)
        
        result = AggregationResult(
            total_requested=len(serial_numbers),
            start_time=datetime.now()
        )
        
        logger.info(f"Fetching {len(serial_numbers)} devices in {total} batches...")
        
        for i, batch in enumerate(batches, 1):
            self._process_batch(i, batch, total)
            if progress_callback:
                progress_callback(i, total)
        
        result.devices = self._results
        result.errors = self._errors
        result.total_fetched = len(self._results)
        result.end_time = datetime.now()
        
        logger.info(f"Done: {result.total_fetched}/{result.total_requested} in {result.duration_seconds:.1f}s")
        return result
    
    def _process_batch(self, batch_num: int, batch: List[str], total: int):
        """Process one batch of serial numbers."""
        try:
            logger.info(f"Batch {batch_num}/{total}: {batch[0]} - {batch[-1]}")
            response = self.api_client.fetch_device_data(batch)
            
            if "data" in response:
                self._results.extend(response["data"])
            else:
                logger.warning(f"Batch {batch_num}: unexpected response")
                
        except Exception as e:
            logger.error(f"Batch {batch_num} failed: {e}")
            self._errors.append({
                "batch_number": batch_num,
                "serial_numbers": batch,
                "error": str(e)
            })
    
    def generate_report(self, result: AggregationResult) -> Dict[str, Any]:
        """Build summary report from results."""
        status_counts = defaultdict(int)
        total_power = 0.0
        
        for device in result.devices:
            status_counts[device.get("status", "Unknown")] += 1
            power_str = device.get("power", "0 kW").replace(" kW", "")
            try:
                total_power += float(power_str)
            except ValueError:
                pass
        
        return {
            "summary": {
                "total_devices_requested": result.total_requested,
                "total_devices_fetched": result.total_fetched,
                "failed_batches": len(result.errors),
                "success_rate": f"{result.success_rate:.1f}%",
                "elapsed_time_seconds": round(result.duration_seconds, 2),
            },
            "statistics": {
                "status_breakdown": dict(status_counts),
                "total_power_kw": round(total_power, 2),
                "average_power_kw": round(total_power / max(1, len(result.devices)), 2)
            },
            "devices": result.devices,
            "errors": result.errors if result.errors else None
        }
