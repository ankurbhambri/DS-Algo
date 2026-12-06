import asyncio

import pytest
from httpx import ASGITransport, AsyncClient, MockTransport, Request, Response

from main import ServiceBreakers, CircuitBreaker, CircuitState, get_services_client, ResilientHttpServicesClient, app


class FakeClock:
    def __init__(self, now: float = 100.0):
        self.now = now

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


@pytest.mark.asyncio
@pytest.mark.parametrize("failed_service", ["recommendations", "notifications"])
@pytest.mark.parametrize("cancelled", [False, True])
async def test_optional_service_failure_and_cancellation(failed_service: str, cancelled: bool):
    from main import Recommendation, UserProfile, get_user_dashboard

    def fail() -> None:
        if cancelled:
            raise asyncio.CancelledError()
        raise ValueError("unavailable")

    class Client:
        async def fetch_user(self, user_id: str) -> UserProfile:
            return UserProfile(user_id=user_id, name="User", email="user@example.com")

        async def fetch_recommendations(self, user_id: str) -> list[Recommendation]:
            if failed_service == "recommendations":
                fail()
            return [Recommendation(item_id="1", title="Item")]

        async def fetch_unread_count(self, user_id: str) -> int:
            if failed_service == "notifications":
                fail()
            return 2

    if cancelled:
        with pytest.raises(asyncio.CancelledError):
            await get_user_dashboard("u1", Client())
    else:
        result = await get_user_dashboard("u1", Client())
        assert result.is_partial
        assert len(result.warnings) == 1
        assert result.recommendations == (
            [] if failed_service == "recommendations" else [Recommendation(item_id="1", title="Item")]
        )
        assert result.unread_notifications == (0 if failed_service == "notifications" else 2)


@pytest.mark.asyncio
async def test_retry_recovers_from_transient_503():
    attempts = {"user": 0}

    def handler(request: Request) -> Response:
        host = request.url.host
        if host == "user-service.internal":
            attempts["user"] += 1
            # Pehle 2 attempts 503 return karenge, 3rd attempt succeed hoga
            if attempts["user"] < 3:
                return Response(503)
            return Response(200, json={"user_id": "u1", "name": "Ankur", "email": "ankur@example.com"})
        if host == "recs-service.internal":
            return Response(200, json=[{"item_id": "1", "title": "DDIA"}])
        return Response(200, json={"unread_count": 2})

    breakers = ServiceBreakers(
        user=CircuitBreaker("user-service", failure_threshold=3),
        recs=CircuitBreaker("recs-service", failure_threshold=3),
        notif=CircuitBreaker("notif-service", failure_threshold=3),
    )
    mock_http = AsyncClient(transport=MockTransport(handler))
    app.dependency_overrides[get_services_client] = lambda: ResilientHttpServicesClient(mock_http, breakers)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        res = await ac.get("/api/v1/dashboard/u1")

    assert res.status_code == 200
    assert attempts["user"] == 3
    assert breakers.user.state == CircuitState.CLOSED

    await mock_http.aclose()
    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_circuit_breaker_opens_and_recovers_via_half_open():
    clock = FakeClock()
    recs_calls = {"count": 0}
    recs_healthy = {"ok": False}

    def handler(request: Request) -> Response:
        host = request.url.host
        if host == "user-service.internal":
            return Response(200, json={"user_id": "u1", "name": "Ankur", "email": "ankur@example.com"})
        if host == "recs-service.internal":
            recs_calls["count"] += 1
            if not recs_healthy["ok"]:
                return Response(503)
            return Response(200, json=[{"item_id": "9", "title": "System Design"}])
        return Response(200, json={"unread_count": 4})

    # Threshold = 2 failures, recovery = 10s
    breakers = ServiceBreakers(
        user=CircuitBreaker("user-service", clock=clock),
        recs=CircuitBreaker("recs-service", failure_threshold=2, recovery_timeout=10.0, clock=clock),
        notif=CircuitBreaker("notif-service", clock=clock),
    )
    mock_http = AsyncClient(transport=MockTransport(handler))
    app.dependency_overrides[get_services_client] = lambda: ResilientHttpServicesClient(mock_http, breakers)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        # Request 1 & 2: Recs fails (each has 1 retry = 2 HTTP calls per request), breaker trips after 2 failed operations
        await ac.get("/api/v1/dashboard/u1")
        await ac.get("/api/v1/dashboard/u1")
        assert breakers.recs.state == CircuitState.OPEN

        calls_when_opened = recs_calls["count"]

        # Request 3: Circuit OPEN hai -> zero network calls to recs-service!
        res3 = await ac.get("/api/v1/dashboard/u1")
        assert res3.status_code == 200
        assert res3.json()["is_partial"] is True
        assert "CircuitBreakerOpenError" in res3.json()["warnings"][0]
        assert recs_calls["count"] == calls_when_opened

        # 10s advance karein aur service healthy karein -> HALF_OPEN probe pass hokar CLOSED ho jayega
        clock.advance(10.0)
        recs_healthy["ok"] = True
        res4 = await ac.get("/api/v1/dashboard/u1")
        assert res4.status_code == 200
        assert res4.json()["is_partial"] is False
        assert breakers.recs.state == CircuitState.CLOSED

    await mock_http.aclose()
    app.dependency_overrides.clear()