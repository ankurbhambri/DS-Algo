import asyncio
import random
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass
from enum import Enum
from typing import Awaitable, Callable, Protocol, TypeVar

import httpx
from fastapi import Depends, FastAPI, HTTPException, Request, status
from pydantic import BaseModel, Field

T = TypeVar("T")


# ==========================================
# 1. Clean Typed Data Models
# ==========================================
class UserProfile(BaseModel):
    user_id: str
    name: str
    email: str


class Recommendation(BaseModel):
    item_id: str
    title: str


class DashboardResponse(BaseModel):
    user: UserProfile
    recommendations: list[Recommendation] = Field(default_factory=list)
    unread_notifications: int = 0
    is_partial: bool = False
    warnings: list[str] = Field(default_factory=list)


# ==========================================
# 2. Circuit Breaker Implementation
# ==========================================
class CircuitState(str, Enum):
    CLOSED = "CLOSED"
    OPEN = "OPEN"
    HALF_OPEN = "HALF_OPEN"


class CircuitBreakerOpenError(Exception):
    def __init__(self, service_name: str):
        super().__init__(f"Circuit breaker is OPEN for {service_name}")
        self.service_name = service_name


class CircuitBreaker:
    def __init__(
        self,
        service_name: str,
        failure_threshold: int = 3,
        recovery_timeout: float = 15.0,
        clock: Callable[[], float] = time.monotonic,
    ):
        self.service_name = service_name
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self._clock = clock

        self.state = CircuitState.CLOSED
        self.failure_count = 0
        self.opened_at: float | None = None
        self._half_open_in_flight = False

    def before_call(self) -> None:
        if self.state == CircuitState.OPEN:
            assert self.opened_at is not None

            # yha pe check kar rahe hain ki recovery timeout complete hua ya nahi
            if (self._clock() - self.opened_at) >= self.recovery_timeout:
                self.state = CircuitState.HALF_OPEN
                self._half_open_in_flight = False
            else:
                raise CircuitBreakerOpenError(self.service_name)

        # yha pe check kar rahe hain ki circuit HALF_OPEN hai ya nahi
        if self.state == CircuitState.HALF_OPEN:
            # Ek waqt mein sirf ek probe request allow karein
            if self._half_open_in_flight:
                raise CircuitBreakerOpenError(self.service_name)
            self._half_open_in_flight = True

    def on_success(self) -> None:
        self.failure_count = 0
        self.opened_at = None
        self._half_open_in_flight = False
        self.state = CircuitState.CLOSED

    def on_failure(self) -> None:
        self._half_open_in_flight = False
        if self.state == CircuitState.HALF_OPEN:
            self._trip()
            return

        self.failure_count += 1
        if self.failure_count >= self.failure_threshold:
            self._trip()

    # yha pe circuit ko OPEN state me daal rahe hain (trip kar rahe hain)
    def _trip(self) -> None:
        self.state = CircuitState.OPEN
        self.opened_at = self._clock()


# ==========================================
# 3. Retry Policy (Exponential Backoff + Jitter)
# ==========================================
@dataclass(frozen=True)
class RetryPolicy:
    max_retries: int = 2
    base_delay: float = 0.05  # 50ms
    max_delay: float = 0.5    # 500ms cap


RETRYABLE_STATUS_CODES = {429, 502, 503, 504}


def _is_retryable(exc: Exception) -> bool:
    if isinstance(exc, (httpx.TimeoutException, httpx.ConnectError, httpx.RemoteProtocolError)):
        return True
    if isinstance(exc, httpx.HTTPStatusError):
        return exc.response.status_code in RETRYABLE_STATUS_CODES
    return False


async def execute_resilient(
    fn: Callable[[], Awaitable[T]],
    breaker: CircuitBreaker,
    policy: RetryPolicy,
    rng: Callable[[float, float], float] = random.uniform,
) -> T:
    # 1. Fail-fast agar circuit OPEN hai
    breaker.before_call()

    last_exc: Exception | None = None
    for attempt in range(policy.max_retries + 1):
        try:
            result = await fn()
            # again yha pe on_success call kar rahe hain agar request successful ho jaye
            # taaki circuit breaker ko pata chal jaye ki service ab healthy hai
            breaker.on_success()
            return result
        except Exception as exc:
            last_exc = exc
            # Non-retryable error (e.g. 400/404) ya retries khatam -> circuit ko failure report karein
            if not _is_retryable(exc) or attempt == policy.max_retries:
                breaker.on_failure()
                raise

            # Exponential backoff with Full Jitter
            cap = min(policy.max_delay, policy.base_delay * (2**attempt))
            await asyncio.sleep(rng(0.0, cap))

    assert last_exc is not None
    raise last_exc


# ==========================================
# 4. Lifespan & Service Registry
# ==========================================
@dataclass
class ServiceBreakers:
    user: CircuitBreaker
    recs: CircuitBreaker
    notif: CircuitBreaker


# yeh lifespan context manager hai jo app ke startup aur shutdown ke time pe circuit breakers aur HTTP client ko initialize karega
# yha pe app ke startup aur shutdown ke time pe HTTP client aur circuit breakers ko manage karne ka logic hoga
@asynccontextmanager # means yeh function ek async context manager return karega jo app ke startup aur shutdown ke time pe execute hoga
async def lifespan(app: FastAPI):

    # Initialize app-level state for circuit breakers and HTTP client
    limits = httpx.Limits(max_connections=100, max_keepalive_connections=20, keepalive_expiry=30.0)

    # Default timeout configuration for HTTP client
    default_timeout = httpx.Timeout(connect=0.5, read=2.0, write=1.0, pool=0.5)

    # App-level breakers taaki state across requests persist kare
    app.state.breakers = ServiceBreakers(
        user=CircuitBreaker("user-service", failure_threshold=4, recovery_timeout=10.0),
        recs=CircuitBreaker("recs-service", failure_threshold=3, recovery_timeout=20.0),
        notif=CircuitBreaker("notif-service", failure_threshold=3, recovery_timeout=20.0),
    )

    async with httpx.AsyncClient(limits=limits, timeout=default_timeout, http2=True) as client:
        app.state.http_client = client
        yield

# Initialize FastAPI app with the custom lifespan context manager
app = FastAPI(title="Resilient Dashboard Aggregator", lifespan=lifespan)


# ==========================================
# 5. Resilient HTTP Services Client
# ==========================================
class InternalServicesClient(Protocol):
    async def fetch_user(self, user_id: str) -> UserProfile: ...
    async def fetch_recommendations(self, user_id: str) -> list[Recommendation]: ...
    async def fetch_unread_count(self, user_id: str) -> int: ...


class ResilientHttpServicesClient:
    USER_TIMEOUT = httpx.Timeout(connect=0.4, read=1.0, write=0.5, pool=0.3)
    RECS_TIMEOUT = httpx.Timeout(connect=0.25, read=0.4, write=0.5, pool=0.2)
    NOTIF_TIMEOUT = httpx.Timeout(connect=0.25, read=0.35, write=0.5, pool=0.2)

    # Critical service ko 2 retries; non-critical ko max 1 fast retry
    USER_RETRY = RetryPolicy(max_retries=2, base_delay=0.05, max_delay=0.3)
    NON_CRITICAL_RETRY = RetryPolicy(max_retries=1, base_delay=0.03, max_delay=0.15)

    def __init__(self, client: httpx.AsyncClient, breakers: ServiceBreakers):
        self.client = client
        self.breakers = breakers

    async def fetch_user(self, user_id: str) -> UserProfile:
        async def _call() -> UserProfile:
            resp = await self.client.get(
                f"http://user-service.internal/v1/users/{user_id}",
                timeout=self.USER_TIMEOUT,
            )
            resp.raise_for_status()
            return UserProfile.model_validate(resp.json())

        return await execute_resilient(_call, self.breakers.user, self.USER_RETRY)

    async def fetch_recommendations(self, user_id: str) -> list[Recommendation]:
        async def _call() -> list[Recommendation]:
            resp = await self.client.get(
                f"http://recs-service.internal/v1/recommendations/{user_id}",
                timeout=self.RECS_TIMEOUT,
            )
            resp.raise_for_status()
            return [Recommendation.model_validate(item) for item in resp.json()]

        return await execute_resilient(_call, self.breakers.recs, self.NON_CRITICAL_RETRY)

    async def fetch_unread_count(self, user_id: str) -> int:
        async def _call() -> int:
            resp = await self.client.get(
                f"http://notif-service.internal/v1/unread/{user_id}",
                timeout=self.NOTIF_TIMEOUT,
            )
            resp.raise_for_status()
            return int(resp.json()["unread_count"])

        return await execute_resilient(_call, self.breakers.notif, self.NON_CRITICAL_RETRY)


def get_services_client(request: Request) -> InternalServicesClient:
    return ResilientHttpServicesClient(
        client=request.app.state.http_client,
        breakers=request.app.state.breakers,
    )


# ==========================================
# 6. Aggregator Endpoint
# ==========================================
@app.get("/api/v1/dashboard/{user_id}", response_model=DashboardResponse)
async def get_user_dashboard(
    user_id: str,
    client: InternalServicesClient = Depends(get_services_client),
) -> DashboardResponse:
    user_res, recs_res, notif_res = await asyncio.gather(
        client.fetch_user(user_id),
        client.fetch_recommendations(user_id),
        client.fetch_unread_count(user_id),
        return_exceptions=True,
    )

    if isinstance(user_res, BaseException):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Critical upstream failure: {type(user_res).__name__}",
        )

    warnings: list[str] = []

    if isinstance(recs_res, BaseException):
        if not isinstance(recs_res, Exception):
            raise recs_res
        recommendations = []
        warnings.append(f"Recommendations unavailable ({type(recs_res).__name__}).")
    else:
        recommendations = recs_res

    if isinstance(notif_res, BaseException):
        if not isinstance(notif_res, Exception):
            raise notif_res
        unread_count = 0
        warnings.append(f"Notifications unavailable ({type(notif_res).__name__}).")
    else:
        unread_count = notif_res

    return DashboardResponse(
        user=user_res,
        recommendations=recommendations,
        unread_notifications=unread_count,
        is_partial=len(warnings) > 0,
        warnings=warnings,
    )