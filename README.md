# EnergyGrid Data Aggregator

Python client to fetch telemetry from 500 solar inverters, handling rate limits and API authentication.

## Project Structure

```
src/
├── config.py         # Settings
├── signature.py      # MD5 signing (URL + Token + Timestamp)
├── rate_limiter.py   # 1 req/sec throttling
├── api_client.py     # HTTP layer
├── aggregator.py     # Batching & aggregation
└── main.py           # Entry point

run.py                # Runner script
server.js             # Mock API (Node.js)
```

## Quick Start

**1. Start the mock server:**
```bash
npm install && npm start
```

**2. Run the client (in a new terminal):**
```bash
python -m venv venv
source venv/bin/activate   # On Windows: venv\Scripts\activate
pip install -r requirements.txt
python run.py
```

## Approach

### Rate Limiting Strategy

The API enforces a strict 1 request/second limit. I implemented a **time-based throttler** that:

1. Records the timestamp of each request
2. Before the next request, calculates how much time has passed
3. If less than 1.05 seconds (added buffer for safety), sleeps for the remaining time
4. Uses a thread lock to ensure accuracy if multiple threads try to make requests

This approach is simple and predictable - no external queues or complex scheduling needed.

### Batching for Throughput

Since we're limited to 1 req/sec anyway, I maximize each request by batching 10 devices (the API max). This means:
- 500 devices ÷ 10 per batch = 50 requests
- 50 requests × 1 sec = ~52 seconds total (with slight overhead)

The alternative (1 device per request) would take 500+ seconds - nearly 10x slower.

### Error Recovery

When things go wrong:
- **429 (rate limited)**: Wait longer using exponential backoff (2s → 4s → 8s)
- **Network failures**: Retry up to 3 times before giving up on that batch
- **Timeouts**: 10 second limit per request, then retry

Failed devices are tracked and reported, so you know exactly what succeeded and what didn't.

### Why Not Concurrency?

Since the API only allows 1 request/second globally, parallelism doesn't help here. Multiple threads would just queue up waiting for the rate limiter anyway. Sequential processing with proper throttling is actually the cleanest solution for this constraint.

## Technical Details

### Signature Generation
Every request needs: `Signature = MD5(URL + Token + Timestamp)`

```python
def generate(self, url: str, timestamp: str) -> str:
    data = url + self.token + timestamp
    return hashlib.md5(data.encode('utf-8')).hexdigest()
```

### Rate Limiter
```python
elapsed = time.time() - self._last_request_time
if elapsed < self.min_interval:
    time.sleep(self.min_interval - elapsed)
```

## Output

```
============================================================
  AGGREGATION COMPLETE
============================================================

Summary:
  • Devices Requested: 500
  • Devices Fetched:   500
  • Success Rate:      100.0%
  • Total Time:        51.66s

Statistics:
  • Status Breakdown:  {'Online': 443, 'Offline': 57}
  • Total Power:       1244.83 kW

Report saved to: aggregation_report.json
```

## Assumptions

- Serial numbers: `SN-000` to `SN-499`
- Timestamp in milliseconds
- 1.05s between requests (safety buffer)
