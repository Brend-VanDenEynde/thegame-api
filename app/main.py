from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from .schemas import ErrorResponse, HealthResponse, SummarizeRequest, SummarizeResponse
from .summarizer import METHOD, summarize

RATE_LIMIT = "10/minute"


def client_ip(request: Request) -> str:
    """Client IP for rate limiting.

    Behind a proxy (Hugging Face Spaces, Render) the TCP peer is the proxy, so
    the real client is the first entry of X-Forwarded-For. Direct connections
    fall back to the socket address.
    """
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        first = forwarded.split(",")[0].strip()
        if first:
            return first
    return request.client.host if request.client else "unknown"


limiter = Limiter(key_func=client_ip, default_limits=[RATE_LIMIT])

app = FastAPI(
    title="TL;DR API",
    description="Free extractive text summarizer (TF-IDF + scikit-learn). No LLM, no API keys.",
    version="1.0.0",
)
app.state.limiter = limiter


@app.exception_handler(RateLimitExceeded)
async def rate_limit_handler(request: Request, exc: RateLimitExceeded) -> JSONResponse:
    return JSONResponse(
        status_code=429,
        content={"detail": "Rate limit exceeded: maximum 10 requests per minute per IP. Try again shortly."},
        headers={"Retry-After": "60"},
    )


app.add_middleware(SlowAPIMiddleware)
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
