"""CLI entry point for the EnergyGrid aggregator."""

import json
import logging
import sys

from .config import APIConfig, TOTAL_DEVICES
from .api_client import EnergyGridAPIClient
from .aggregator import DeviceDataAggregator


def setup_logging(verbose: bool = False):
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format='%(asctime)s - %(levelname)s - %(message)s'
    )


def print_banner():
    print("=" * 60)
    print("  EnergyGrid Data Aggregator")
    print("  Fetching telemetry from 500 solar inverters")
    print("=" * 60)
    print()


def print_summary(report: dict):
    s = report["summary"]
    stats = report["statistics"]
    
    print()
    print("=" * 60)
    print("  AGGREGATION COMPLETE")
    print("=" * 60)
    print()
    print("Summary:")
    print(f"  • Devices Requested: {s['total_devices_requested']}")
    print(f"  • Devices Fetched:   {s['total_devices_fetched']}")
    print(f"  • Success Rate:      {s['success_rate']}")
    print(f"  • Total Time:        {s['elapsed_time_seconds']}s")
    print()
    print("Statistics:")
    print(f"  • Status Breakdown:  {stats['status_breakdown']}")
    print(f"  • Total Power:       {stats['total_power_kw']} kW")
    print(f"  • Average Power:     {stats['average_power_kw']} kW")
    
    if report.get('errors'):
        print()
        print(f"Errors: {len(report['errors'])} batch(es) failed")
        for err in report['errors']:
            print(f"  • Batch {err['batch_number']}: {err['error']}")


def save_report(report: dict, filename: str = "aggregation_report.json"):
    with open(filename, 'w') as f:
        json.dump(report, f, indent=2)
    print(f"\nReport saved to: {filename}")


def main() -> int:
    setup_logging()
    logger = logging.getLogger(__name__)
    
    print_banner()
    
    config = APIConfig()
    client = EnergyGridAPIClient(config)
    aggregator = DeviceDataAggregator(client)
    
    try:
        serial_numbers = aggregator.generate_serial_numbers(TOTAL_DEVICES)
        logger.info(f"Generated {len(serial_numbers)} serial numbers")
        
        result = aggregator.fetch_all_devices(serial_numbers)
        report = aggregator.generate_report(result)
        
        print_summary(report)
        save_report(report)
        return 0
        
    except ConnectionError:
        print("\nERROR: Can't connect to API server.")
        print("Start the mock server first: npm start")
        return 1
        
    except KeyboardInterrupt:
        print("\n\nCancelled.")
        return 1
        
    except Exception as e:
        logger.exception(f"Error: {e}")
        return 1
        
    finally:
        client.close()


if __name__ == "__main__":
    sys.exit(main())
