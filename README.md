---
title: TL;DR API
colorFrom: blue
colorTo: indigo
sdk: docker
app_port: 7860
pinned: false
license: mit
---

# TL;DR API

A free, public REST API that summarizes long text by picking its most important sentences.
It is **extractive** and uses classic machine learning (scikit-learn TF-IDF). There is **no LLM, no external AI service and no API key**, so nobody can run up a bill by abusing it.

Public URL: https://api-tldr.vandeneyndebrend.dev

Playground: https://api-tldr.vandeneyndebrend.dev/

Interactive docs (Swagger): https://api-tldr.vandeneyndebrend.dev/docs

## Example

```bash
curl -X POST "https://api-tldr.vandeneyndebrend.dev/v1/summarize" \
  -H "Content-Type: application/json" \
  -d '{"text": "Cats are small animals. Cats like to sleep all day. Dogs bark loudly. Cats and dogs are common pets. The weather is nice.", "max_sentences": 2}'
```

Response:

```json
{
  "summary": "Cats are small animals. Cats and dogs are common pets.",
  "input_chars": 121,
  "method": "tfidf-extractive"
}
```

### Endpoints

| Method | Path            | Description                                  |
|--------|-----------------|----------------------------------------------|
| GET    | `/health`       | Returns `{"status": "ok"}`                   |
| POST   | `/v1/summarize` | Body: `{"text": str, "max_sentences": 1-10}` (default 3) |
| GET    | `/`             | Landing page with a live playground          |
| GET    | `/docs`         | Dark-themed Swagger UI                      |
| GET    | `/openapi.json` | OpenAPI schema                               |

## How the model works

1. The text is split into sentences with a regex (`.`, `!`, `?`, `…` followed by whitespace, or a line break).
2. Every sentence becomes a TF-IDF vector (`TfidfVectorizer`, sublinear term frequency).
3. Each sentence is scored by its cosine similarity with the TF-IDF vector of the whole text.
4. The `max_sentences` best sentences are returned in their original order.

Edge cases: empty text is rejected (422); fewer sentences than requested (or a single sentence) returns the text as is; text without punctuation is split on line breaks, otherwise treated as one sentence.

### Limitations

- **Extractive only**: it copies existing sentences, it never rewrites or paraphrases.
- **No understanding of meaning**: it only counts word statistics, so it can miss the real point, ignore sarcasm or negation, and may pick sentences that lose context (e.g. "He said no.").
- Works best on structured prose such as articles. No stop-word list is used, so it is language-agnostic but a bit noisier.
- Sentence splitting is a simple regex: abbreviations such as "e.g. " or "Dr. " can cause wrong splits.

## Limits and security

- `text`: required, not empty, at most **20 000 characters**.
- `max_sentences`: 1 to 10 (default 3).
- Request body: at most **256 KB**; larger bodies get **413** before they are parsed.
- Invalid input returns **422**.
- **10 requests per minute per IP** (`slowapi`); exceeding it returns **429** with `{"detail": "Rate limit exceeded: ..."}`.
- The client IP is read from `X-Forwarded-For`, counted from the right so it cannot be spoofed. Set `TRUSTED_PROXY_HOPS` (default `1`) to the number of proxies in front of the app. Optional `CLIENT_IP_HEADER` (off by default): behind Cloudflare you can set `CLIENT_IP_HEADER=cf-connecting-ip` instead; only do this if the app is reachable exclusively through Cloudflare, otherwise the header can be spoofed.
- Responses include `X-RateLimit-*` headers.
- CORS allows only `GET` and `POST`.
- The limiter is in memory and per process: run a single worker (the default in the Dockerfile).
- No secrets in the repo; `.env`, `.venv` and `__pycache__` are git-ignored.

## Run locally

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt   # use requirements.txt for runtime only
uvicorn app.main:app --reload --port 7860
```

Open http://localhost:7860/ for the playground or http://localhost:7860/docs for the API docs. The docs page loads Swagger UI from the jsDelivr CDN. `/`, `/docs`, `/openapi.json` and `/static` are not rate limited.

With Docker:

```bash
docker build -t tldr-api .
docker run --rm -p 7860:7860 tldr-api
curl localhost:7860/health
```

## Run the tests

```bash
pytest -v
```

## License

[MIT](LICENSE)
