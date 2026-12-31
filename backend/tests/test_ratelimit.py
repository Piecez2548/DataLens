import pytest
from fastapi.testclient import TestClient

from app import ratelimit
from app.main import app


@pytest.fixture
def hosted(monkeypatch):
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setattr(ratelimit, "limiter", ratelimit.SlidingWindow(limit=2))


def post(client, path="/api/analyze", ip="203.0.113.1"):
    return client.post(path, files={"file": ("a.csv", b"x\n1\n")}, headers={"x-real-ip": ip})


def test_hosted_requests_over_the_limit_get_429(hosted):
    client = TestClient(app)
    # No attestation, so these are refused with 400, but they still count.
    assert [post(client).status_code for _ in range(2)] == [400, 400]
    for path in ("/api/analyze", "/api/redact"):
        blocked = post(client, path)
        assert blocked.status_code == 429
        assert 1 <= int(blocked.headers["retry-after"]) <= 60
        assert blocked.headers["cache-control"].startswith("no-store")
    assert post(client, ip="203.0.113.2").status_code == 400
    assert client.get("/api/health", headers={"x-real-ip": "203.0.113.1"}).status_code == 200


def test_local_runs_are_not_limited(monkeypatch):
    monkeypatch.delenv("VERCEL", raising=False)
    monkeypatch.setattr(ratelimit, "limiter", ratelimit.SlidingWindow(limit=1))
    client = TestClient(app)
    assert [post(client).status_code for _ in range(3)] == [200, 200, 200]


def test_window_slides_and_memory_is_bounded():
    window = ratelimit.SlidingWindow(limit=1, window=60, max_clients=2)
    assert window.retry_after("a", 0) == 0
    assert window.retry_after("a", 30) == 30
    assert window.retry_after("a", 60) == 0
    window.retry_after("b", 61)
    window.retry_after("c", 62)
    assert list(window.hits) == ["b", "c"]
