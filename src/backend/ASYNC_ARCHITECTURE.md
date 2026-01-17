# Async Architecture Implementation

## Overview

All three distributed service modules (Selector, Prober, Alerter) have been rewritten to use async/await for high-throughput, non-blocking I/O operations. This enables the platform to handle thousands of concurrent operations with minimal resource overhead.

## Architecture Pattern

All three modules follow the same pattern:

```python
# 1. Create event loop
loop = asyncio.new_event_loop()

# 2. Initialize async resources (pools, sessions)
pool = await get_db_pool()
session = aiohttp.ClientSession()

# 3. Pub/Sub callback schedules async work
def callback(message):
    future = asyncio.run_coroutine_threadsafe(
        process_message_async(...),
        loop
    )
    future.result(timeout=60)  # Wait with timeout
    message.ack()

# 4. Event loop runs in background thread
loop_thread = threading.Thread(target=loop.run_forever, daemon=True)
loop_thread.start()
```

## Advisory Locks (Alerter)

**Critical Implementation Details:**

The alerter uses PostgreSQL advisory locks to prevent duplicate alerts when multiple instances process the same user:

```python
# Generate stable lock ID from user_id (MD5 hash)
lock_id = get_stable_lock_id(user_id)

# Acquire lock
await conn.execute("SELECT pg_advisory_lock($1)", lock_id)

# CRITICAL SECTION (while holding lock):
# 1. Read incident details
# 2. Read user state (last alert round, severity, cooldown)
# 3. Check if alert should be sent
# 4. Update user record
# 5. Release lock
await conn.execute("SELECT pg_advisory_unlock($1)", lock_id)

# NON-CRITICAL (after releasing lock):
# 6. Send HTTP request (async, non-blocking)
# 7. Log to EventLog
```

**Key Points:**
- Lock held only during database operations (minimal duration)
- Lock released BEFORE HTTP requests (prevents blocking other instances)
- Uses MD5 hash for stable lock IDs across instances
- 30s lock timeout prevents infinite waits from crashed instances

## Usage

```bash
# Selector (async)
python3 backend/selector/selector_async.py --subscription selector-sub

# Prober (async)
python3 backend/prober/prober_async.py --subscription prober-sub

# Alerter (async)
python3 backend/alerter/alerter_async.py --subscription alerter-sub
```

## Concurrency Limits

Each module has tunable concurrency:

**Prober:**
```python
connector = aiohttp.TCPConnector(limit=100)  # Max 100 concurrent HTTP requests
```

**Alerter:**
```python
connector = aiohttp.TCPConnector(limit=100)  # Max 100 concurrent alert deliveries
```

**Database Pool:**
```python
pool = await asyncpg.create_pool(
    min_size=2,   # Min connections
    max_size=20   # Max connections
)
```

Adjust these based on your infrastructure capacity.

## Error Handling

All modules include:
- Timeout protection (60s max per operation)
- Exception handling with traceback logging
- Graceful degradation (nack on failure → retry)
- Connection cleanup in finally blocks

## Thread Safety

**Advisory Locks:**
- Per-user locking prevents race conditions
- Multiple alerters can run safely
- Different users processed in parallel

**Database Pools:**
- asyncpg handles connection pooling
- Thread-safe for concurrent access
- Automatic connection recycling

**HTTP Sessions:**
- aiohttp session is async-safe
- Single session shared across coroutines
- Connection pooling built-in
