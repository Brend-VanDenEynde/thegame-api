from __future__ import annotations

import hashlib
import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from .middleware import BodySizeLimitMiddleware
from .schemas import ErrorResponse, HealthResponse, SummarizeRequest, SummarizeResponse
from .summarizer import METHOD, summarize

RATE_LIMIT = "10/minute"


# Number of trusted reverse proxies in front of the app (Hugging Face Spaces,
# Render: 1). Each proxy appends the address it received the request from, so
# the real client is the Nth entry from the *right*; anything further left is
# client-controlled and could be spoofed to dodge the rate limit.
TRUSTED_PROXY_HOPS = max(1, int(os.environ.get("TRUSTED_PROXY_HOPS", "1")))


# Optional: name of a header that a trusted CDN sets to the real client IP,
# e.g. "cf-connecting-ip" behind Cloudflare. Off by default because the header
# is spoofable if clients can reach the app without going through the CDN.
CLIENT_IP_HEADER = os.environ.get("CLIENT_IP_HEADER", "").strip().lower()


def client_ip(request: Request) -> str:
    """Client IP used as the rate-limit key (proxy-aware, spoof-resistant)."""
    if CLIENT_IP_HEADER:
        value = request.headers.get(CLIENT_IP_HEADER, "").strip()
        if value:
            return value
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        hops = [h.strip() for h in forwarded.split(",") if h.strip()]
        if hops:
            return hops[-min(TRUSTED_PROXY_HOPS, len(hops))]
    return request.client.host if request.client else "unknown"


limiter = Limiter(key_func=client_ip, default_limits=[RATE_LIMIT], headers_enabled=True)

app = FastAPI(
    title="TL;DR API",
    description="Free extractive text summarizer (TF-IDF + scikit-learn). No LLM, no API keys.",
    version="1.0.0",
    # Docs are served by the custom routes below (themed UI, not rate limited).
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)
app.state.limiter = limiter


# Must be a plain (sync) function: slowapi's middleware ignores async handlers.
@app.exception_handler(RateLimitExceeded)
def rate_limit_handler(request: Request, exc: RateLimitExceeded) -> JSONResponse:
    return JSONResponse(
        status_code=429,
        content={"detail": "Rate limit exceeded: maximum 10 requests per minute per IP. Try again shortly."},
        headers={"Retry-After": "60"},
    )


app.add_middleware(SlowAPIMiddleware)
app.add_middleware(BodySizeLimitMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


@app.get("/health", response_model=HealthResponse)
@limiter.exempt
def health() -> HealthResponse:
    return HealthResponse(status="ok")


@app.post(
    "/v1/summarize",
    response_model=SummarizeResponse,
    responses={422: {"model": ErrorResponse}, 429: {"model": ErrorResponse}},
)
def summarize_endpoint(request: Request, body: SummarizeRequest) -> SummarizeResponse:
    return SummarizeResponse(
        summary=summarize(body.text, body.max_sentences),
        input_chars=len(body.text),
        method=METHOD,
    )



# --- Web UI: landing/playground, themed Swagger docs and OpenAPI schema ---
# Exempt from the API rate limit so that browsing the docs never uses up the
# 10 requests/minute meant for /v1/summarize. They only serve static content.
STATIC_DIR = Path(__file__).parent / "static"

# Cache busting: asset URLs carry a hash of the static files, so a CDN (e.g.
# Cloudflare) can never serve a stale stylesheet together with a newer page.
ASSET_VERSION = hashlib.sha1(
    b"".join(p.read_bytes() for p in sorted(STATIC_DIR.rglob("*")) if p.is_file())
).hexdigest()[:10]


class CachedStaticFiles(StaticFiles):
    def file_response(self, *args, **kwargs):
        response = super().file_response(*args, **kwargs)
        response.headers["Cache-Control"] = "public, max-age=86400"
        return response


def _page(name: str) -> HTMLResponse:
    html = (STATIC_DIR / name).read_text(encoding="utf-8").replace("__V__", ASSET_VERSION)
    return HTMLResponse(html, headers={"Cache-Control": "no-cache"})


app.mount("/static", CachedStaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", include_in_schema=False)
@limiter.exempt
def index() -> HTMLResponse:
    return _page("index.html")


@app.get("/docs", include_in_schema=False)
@limiter.exempt
def docs() -> HTMLResponse:
    return _page("docs.html")


@app.get("/openapi.json", include_in_schema=False)
@limiter.exempt
def openapi_schema() -> JSONResponse:
    return JSONResponse(app.openapi())
