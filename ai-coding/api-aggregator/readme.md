# API Aggregator

A FastAPI application that fetches a user's profile, recommendations, and unread
notification count concurrently and combines them into one dashboard response.
It uses a shared HTTPX client, per-service timeouts, retries with exponential
backoff and jitter, and per-service circuit breakers.

## Requirements

- Python 3.10 or newer.
- Dependencies in [requirement.txt](requirement.txt), including test dependencies.
  HTTPX's `http2` extra is required because the app enables HTTP/2.
- Reachable upstream services for real dashboard requests (see below).

## Setup and run

From the workspace root, run these commands in PowerShell:

```powershell
cd .\DS-Algo\ai-coding\api-aggregator
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirement.txt
.\.venv\Scripts\python.exe -m uvicorn main:app --reload
```

Using the virtual environment's Python directly avoids needing to activate it.
`--reload` is for local development; stop the server with `Ctrl+C`.

### Activate the virtual environment (optional)

From the project directory in PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirement.txt
python -m uvicorn main:app --reload
```

If PowerShell blocks the activation script, allow scripts for the current
terminal session only, then retry activation:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
.\.venv\Scripts\Activate.ps1
```

If an organization policy prevents activation, use the virtual environment's
Python directly as shown above.

To leave the virtual environment:

```powershell
deactivate
```

- Server: <http://127.0.0.1:8000>
- Interactive API documentation: <http://127.0.0.1:8000/docs>
- OpenAPI schema: <http://127.0.0.1:8000/openapi.json>

In another PowerShell terminal, request a dashboard:

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/dashboard/u1"
```

### Upstream services

The URLs are currently hard-coded in [main.py](main.py); there are no environment
variable overrides or bundled upstream servers. These hostnames must resolve and
the services must be reachable from the app:

| Service | GET URL | Expected JSON |
| --- | --- | --- |
| User | `http://user-service.internal/v1/users/{user_id}` | `{"user_id":"u1","name":"User","email":"user@example.com"}` |
| Recommendations | `http://recs-service.internal/v1/recommendations/{user_id}` | `[{"item_id":"1","title":"Item"}]` |
| Notifications | `http://notif-service.internal/v1/unread/{user_id}` | `{"unread_count":2}` |

The server and API docs can start without these services, but dashboard requests
will return HTTP 502 if the user service is unavailable.

## Endpoint behavior

`GET /api/v1/dashboard/{user_id}` returns a successful response such as:

```json
{
  "user": {
    "user_id": "u1",
    "name": "User",
    "email": "user@example.com"
  },
  "recommendations": [
    {"item_id": "1", "title": "Item"}
  ],
  "unread_notifications": 2,
  "is_partial": false,
  "warnings": []
}
```

- User-service failure is critical and returns HTTP 502 with a `detail` message.
- Recommendation failure returns HTTP 200 with an empty recommendation list.
- Notification failure returns HTTP 200 with an unread count of `0`.
- Optional-service failures set `is_partial` to `true` and include warnings.
- Cancellation of an optional-service task propagates rather than becoming a
  partial response.

Timeouts, connection errors, remote protocol errors, and HTTP 429/502/503/504
responses are retryable. The user service gets up to two retries; optional
services get up to one. Circuit breakers count failed operations after retry
handling, not individual retry attempts.

| Service | Failures before opening | Recovery wait |
| --- | --- | --- |
| User | 4 | 10 seconds |
| Recommendations | 3 | 20 seconds |
| Notifications | 3 | 20 seconds |

An open breaker rejects calls without contacting its service. After the recovery
wait, it permits one half-open probe; success closes the breaker and failure
reopens it. Breaker state is in memory, shared across requests within an app
process, and reset on restart.

## Run tests

From the project directory after setup:

```powershell
.\.venv\Scripts\python.exe -m pytest tests.py -v
```

Pass `tests.py` explicitly: its name does not match pytest's default `test_*.py`
or `*_test.py` discovery patterns.

To run an individual test or selected group:

```powershell
.\.venv\Scripts\python.exe -m pytest tests.py::test_retry_recovers_from_transient_503 -v
.\.venv\Scripts\python.exe -m pytest tests.py -k optional_service -v
```

### Existing test cases

The suite in [tests.py](tests.py) contains six cases:

| Test | Coverage |
| --- | --- |
| `test_optional_service_failure_and_cancellation` | Four parameterized cases: recommendation/notification failure returns a partial response with the correct fallback, while cancellation of either service propagates. |
| `test_retry_recovers_from_transient_503` | User service returns two HTTP 503 responses, succeeds on the third attempt, and leaves its breaker closed. |
| `test_circuit_breaker_opens_and_recovers_via_half_open` | Recommendation failures open the breaker; further requests skip that upstream and return partial responses; a successful probe after the recovery wait closes the breaker. |

Tests use fake clients, HTTPX mock/ASGI transports, and a fake clock. They do not
require a running Uvicorn server or live upstream services. The circuit-breaker
test uses its own threshold and recovery wait rather than the app defaults.
