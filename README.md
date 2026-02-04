# EnergyGrid Data Aggregator

A robust Python client application to fetch real-time telemetry from 500 solar inverters, navigating strict rate limits and security protocols.

## Project Overview

This solution implements a data aggregator client that:
- Generates 500 dummy serial numbers (SN-000 to SN-499)
- Fetches telemetry data from the EnergyGrid Mock API
- Handles rate limiting (1 request/second) and batch limits (10 devices/request)
- Implements secure request signing using MD5 hashing
- Aggregates results into a comprehensive report

---

## Prerequisites

- **Python 3.7+** (for the client)
- **Node.js v14+** (for the mock server)
- **npm** (Node Package Manager)

---

## Quick Start

### Step 1: Start the Mock API Server

```bash
# Install Node.js dependencies
npm install

# Start the mock server
npm start
```

You should see:
```
⚡ EnergyGrid Mock API running on port 3000
   Constraints: 1 req/sec, Max 10 items/batch
```

### Step 2: Run the Python Client

In a **new terminal**:

```bash
# Install Python dependencies
pip install -r requirements.txt

# Run the aggregator client
python energygrid_client.py
```

---

## Solution Architecture

### Modular Design

The solution follows a clean, modular architecture with clear separation of concerns:

```
energygrid_client.py
├── APIConfig           # Configuration dataclass
├── SignatureGenerator  # Security module for MD5 signature generation
├── RateLimiter         # Rate limiting logic (1 req/sec)
├── EnergyGridAPIClient # HTTP client with retry logic
└── DeviceDataAggregator # Business logic for batching & aggregation
```

### Key Components

| Module | Responsibility |
|--------|----------------|
| `SignatureGenerator` | Generates MD5 signatures: `MD5(URL + Token + Timestamp)` |
| `RateLimiter` | Ensures minimum 1-second gap between requests |
| `EnergyGridAPIClient` | Handles HTTP communication, auth headers, and retries |
| `DeviceDataAggregator` | Batches devices, tracks progress, aggregates results |

---

## Approach & Design Decisions

### 1. Rate Limiting Strategy

The `RateLimiter` class uses a time-based approach:
- Tracks the timestamp of the last request
- Before each request, calculates if enough time has passed
- If not, blocks (sleeps) until the rate limit window expires
- This ensures strict compliance with the 1 request/second limit

```python
# Simplified logic
elapsed = time.time() - last_request_time
if elapsed < 1.0:
    time.sleep(1.0 - elapsed)
```

### 2. Batching Optimization

With 500 devices and a batch limit of 10:
- Total batches: 50 requests
- At 1 request/second: ~50 seconds total
- The client processes all devices in the **minimum possible time**

### 3. Cryptographic Signature

Every request includes:
- `timestamp`: Current time in milliseconds
- `signature`: MD5 hash of `URL + Token + Timestamp`

This is generated fresh for each request to ensure validity.

### 4. Error Handling & Retries

The client implements robust error handling:
- **429 Too Many Requests**: Exponential backoff retry (2^attempt seconds)
- **Network errors**: Up to 3 retry attempts with backoff
- **Timeout**: 10-second request timeout with retries
- **Batch failures**: Logged and included in the final report

---

## Output

The client generates:

1. **Console output**: Real-time progress and summary statistics
2. **JSON report** (`aggregation_report.json`): Complete data for all devices

### Sample Output

```
============================================================
  EnergyGrid Data Aggregator
  Fetching telemetry from 500 solar inverters
============================================================

2026-02-04 10:30:00 - INFO - Generated 500 serial numbers
2026-02-04 10:30:00 - INFO - Starting data fetch: 500 devices in 50 batches
2026-02-04 10:30:00 - INFO - Estimated time: ~50 seconds (1 request/second rate limit)
2026-02-04 10:30:00 - INFO - Processing batch 1/50 (10 devices: SN-000 to SN-009)
...

============================================================
  AGGREGATION COMPLETE
============================================================

Summary:
  • Devices Requested: 500
  • Devices Fetched:   500
  • Success Rate:      100.0%
  • Total Time:        51.23s

Statistics:
  • Status Breakdown:  {'Online': 452, 'Offline': 48}
  • Total Power:       1247.50 kW
  • Average Power:     2.50 kW

Full report saved to: aggregation_report.json
```

---

## Assumptions

1. **Serial Number Format**: Generated as `SN-000` to `SN-499` (3-digit zero-padded)
2. **Token**: Uses the provided token `interview_token_123`
3. **Timestamp**: Uses milliseconds (as per server implementation)
4. **Signature Format**: MD5 hash in lowercase hexadecimal
5. **Rate Limit Buffer**: Strict 1-second minimum between requests

---

## Mock API Details

-   **Base URL:** `http://localhost:3000`
-   **Endpoint:** `POST /device/real/query`
-   **Auth Token:** `interview_token_123`

### Security Headers Required
Every request must include:
- `timestamp`: Current time in milliseconds
- `signature`: `MD5(URL + Token + timestamp)`

### Constraints
- **Rate Limit:** 1 request per second
- **Batch Size:** Max 10 serial numbers per request

---

## File Structure

```
├── energygrid_client.py  # Python client solution
├── requirements.txt      # Python dependencies
├── server.js             # Mock API server
├── package.json          # Node.js dependencies
├── instructions.md       # Assignment requirements
└── README.md             # This documentation
```

---

## Testing

To verify the solution works correctly:

1. Start the mock server and observe the logs
2. Run the Python client
3. Confirm no 429 errors in server logs (rate limit respected)
4. Verify all 500 devices are fetched
5. Check `aggregation_report.json` for complete data
