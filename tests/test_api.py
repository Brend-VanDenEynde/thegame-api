import pytest
from fastapi.testclient import TestClient

from app.main import app, limiter

TEXT = (
    "Cats are small animals. Cats like to sleep all day. Dogs bark loudly. "
    "Cats and dogs are common pets. The weather is nice."
)


@pytest.fixture(autouse=True)
def reset_limiter():
    limiter.reset()
    yield
    limiter.reset()


@pytest.fixture()
def client():
    return TestClient(app)


def test_health_ok(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_valid_summary(client):
    r = client.post("/v1/summarize", json={"text": TEXT, "max_sentences": 2})
    assert r.status_code == 200
    body = r.json()
    assert body["method"] == "tfidf-extractive"
    assert body["input_chars"] == len(TEXT)
    assert 0 < len(body["summary"]) <= len(TEXT)


def test_default_max_sentences(client):
    r = client.post("/v1/summarize", json={"text": TEXT})
    assert r.status_code == 200


@pytest.mark.parametrize("text", ["", "   \n "])
def test_empty_text_422(client, text):
    assert client.post("/v1/summarize", json={"text": text}).status_code == 422


def test_missing_text_422(client):
    assert client.post("/v1/summarize", json={}).status_code == 422


def test_text_too_long_422(client):
    r = client.post("/v1/summarize", json={"text": "a" * 20_001})
    assert r.status_code == 422


def test_text_at_limit_ok(client):
    assert client.post("/v1/summarize", json={"text": "a" * 20_000}).status_code == 200


@pytest.mark.parametrize("n", [0, 11, -1])
def test_max_sentences_out_of_range_422(client, n):
    r = client.post("/v1/summarize", json={"text": TEXT, "max_sentences": n})
    assert r.status_code == 422


def test_rate_limit_429_after_10_calls(client):
    payload = {"text": TEXT}
    for _ in range(10):
        assert client.post("/v1/summarize", json=payload).status_code == 200
    r = client.post("/v1/summarize", json=payload)
    assert r.status_code == 429
    assert "Rate limit" in r.json()["detail"]


def test_rate_limit_is_per_forwarded_ip_and_not_spoofable(client):
    payload = {"text": TEXT}
    for i in range(10):
        client.post("/v1/summarize", json=payload, headers={"X-Forwarded-For": f"spoof-{i}, 1.1.1.1"})
    blocked = client.post("/v1/summarize", json=payload, headers={"X-Forwarded-For": "1.1.1.1"})
    other = client.post("/v1/summarize", json=payload, headers={"X-Forwarded-For": "2.2.2.2"})
    assert blocked.status_code == 429
    assert other.status_code == 200


def test_cors_only_get_and_post(client):
    r = client.options(
        "/v1/summarize",
        headers={"Origin": "https://example.com", "Access-Control-Request-Method": "DELETE"},
    )
    assert r.status_code == 400
    ok = client.options(
        "/v1/summarize",
        headers={"Origin": "https://example.com", "Access-Control-Request-Method": "POST"},
    )
    assert ok.status_code == 200
    assert set(ok.headers["access-control-allow-methods"].replace(" ", "").split(",")) == {"GET", "POST"}


def test_docs_available(client):
    assert client.get("/docs").status_code == 200


def test_client_ip_header_takes_precedence(monkeypatch):
    from starlette.requests import Request

    from app import main

    monkeypatch.setattr(main, "CLIENT_IP_HEADER", "cf-connecting-ip")

    def make(headers):
        return Request({"type": "http", "headers": [(k.encode(), v.encode()) for k, v in headers.items()],
                        "client": ("10.0.0.1", 1234)})

    both = make({"cf-connecting-ip": "5.5.5.5", "x-forwarded-for": "6.6.6.6, 7.7.7.7"})
    assert main.client_ip(both) == "5.5.5.5"
    # header missing -> falls back to X-Forwarded-For handling
    assert main.client_ip(make({"x-forwarded-for": "6.6.6.6, 7.7.7.7"})) == "7.7.7.7"


def test_oversized_body_413(client):
    r = client.post("/v1/summarize", content=b"x" * (300 * 1024), headers={"Content-Type": "application/json"})
    assert r.status_code == 413
    assert "too large" in r.json()["detail"]


def test_chunked_oversized_body_413(client):
    def chunks():
        for _ in range(40):
            yield b"x" * 10_000

    r = client.post("/v1/summarize", content=chunks(), headers={"Content-Type": "application/json"})
    assert r.status_code == 413


def test_ratelimit_headers_present(client):
    r = client.post("/v1/summarize", json={"text": TEXT})
    assert r.status_code == 200
    assert "x-ratelimit-limit" in r.headers
    assert "x-ratelimit-remaining" in r.headers


def test_landing_page_and_static_assets(client):
    r = client.get("/")
    assert r.status_code == 200 and "TL;DR API" in r.text
    assert client.get("/static/theme.css").status_code == 200
    assert client.get("/static/swagger-theme.css").status_code == 200


def test_openapi_schema_lists_endpoints(client):
    paths = client.get("/openapi.json").json()["paths"]
    assert "/v1/summarize" in paths and "/health" in paths
    assert "/docs" not in paths


def test_browsing_docs_does_not_use_rate_limit(client):
    for _ in range(15):
        assert client.get("/docs").status_code == 200
        assert client.get("/openapi.json").status_code == 200
        assert client.get("/").status_code == 200
    assert client.post("/v1/summarize", json={"text": TEXT}).status_code == 200


@pytest.mark.parametrize("path", ["/", "/docs"])
def test_pages_use_versioned_assets_and_are_not_cached(client, path):
    r = client.get(path)
    assert r.status_code == 200
    assert "__V__" not in r.text
    assert "/static/theme.css?v=" in r.text
    assert r.headers["cache-control"] == "no-cache"


def test_static_assets_have_cache_header(client):
    r = client.get("/static/theme.css")
    assert r.status_code == 200
    assert "max-age" in r.headers["cache-control"]
