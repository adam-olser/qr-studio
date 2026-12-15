# QR Studio: architecture

Read this with `docs/rules.md`. The rules say what must stay true; this says how the pieces fit.

## 1. Shape

```text
 browser (React, GitHub Pages)                 server (FastAPI, Render)
 ┌───────────────────────────┐   HTTPS   ┌─────────────────────────────────────────┐
 │ components ─▶ hooks       │──────────▶│ middleware (abuse protection)           │
 │                 │         │           │   ▼                                     │
 │              services ────┼───────────┼─▶ api (routes: validate, call, respond) │
 │          (axios client)   │           │   ▼                                     │
 └───────────────────────────┘           │ services (qr_generator, qr_svg)         │
                                         │   ▼                                     │
                                         │ core (config, cache, validators,        │
                                         │   exceptions, security, webhook_lab)    │
                                         └──────────┬──────────────────────────────┘
                                                    ▼
                                            Redis (cache, rate limits)
```

One FastAPI process family and one static single-page app. There is no database: the only state is a Redis cache and rate-limit counters, and the service works (slower) without Redis.

## 2. Backend

| Layer | Holds | Rule |
|---|---|---|
| `main` | app wiring: CORS, middleware, routers, startup | composition only |
| `api` | `qr.py` (generate, presets, styles, validate-url), `health.py`, `admin.py` | validate input, call one service, map the result; no rendering |
| `middleware` | abuse protection (rate limits, IP blocking) | uses `core` |
| `services` | `qr_generator.py` (PNG), `qr_svg.py` (SVG) | no web framework, no Redis; pure rendering |
| `core` | settings, cache, validators, exceptions, error handlers, security helpers, `webhook_lab.py` (outbound events) | no imports from the layers above |

Enforced by import-linter; see rules 1–2 for the one known exception.

### One config, two renderers

`QRConfig` (a dataclass in `qr_generator.py`) is the single description of a code: payload, size, module style, colors, eyes (frame, ball, roundness, color), logo, output. Its fields double as the cache key.

- **PNG** (`QRGeneratorService._render`): encode with `qrcode`, draw modules at an even box size near the target size, replace the three finder patterns with antialiased eyes drawn through a supersampled mask, add the logo plate, round the corners, quantize, encode. Runs in a worker thread.
- **SVG** (`qr_svg.render_svg`): the same shapes as paths in module units inside one scaled group, the same eye geometry, the same logo plate. The logo is re-encoded through Pillow, so only a plain PNG is embedded.

A new module style or eye option must exist in both. Scannability is verified by decoding output with ZXing, which is a manual check; it is not in CI.

### Request flow: `POST /api/v1/qr/generate-form`

1. Middleware: rate limit and abuse checks.
2. The route builds a `QRGenerationRequest`; field validators check enums, hex colors and the payload, and raise `ValidationError` (422).
3. The logo, if any, is checked (filename, content scan, type and size) and read.
4. Cache lookup by config and logo hash. On a miss the service renders (`png` or `svg`), and the bytes are cached.
5. A `qr.generated` event with metadata only goes to Webhook Lab; failures send `qr.failed` with the exception class only.
6. The response streams the bytes with the matching content type and filename.

Presets are static. Preset thumbnails are static PNGs in `frontend/public/presets/`, served by Pages (re-render with `backend/scripts/render_preset_thumbnails.py`; a test fails on drift); the presets cache key is versioned (`qr_studio:presets:v2`) so a change to preset fields never serves stale data.

### Errors

Exceptions derive from `QRStudioException`. `ValidationError` is 422; the HTTP-flavored exceptions carry their own status; anything unexpected becomes a 500 with the shared `{message, error_code, details}` shape. Only `core/error_handlers` maps exceptions to responses.

## 3. Frontend

| Folder | Holds |
|---|---|
| `components/qr` | `QRGenerator` (page), `PayloadForm`, `StyleControls`, `LogoUpload`, `URLInput`, `Disclosure` |
| `components/ui` | generic primitives (button, card, slider, input, ...) |
| `hooks` | `useQRGeneration` (config, preview, download, presets, validation), `useTheme` |
| `services` | `qrClient`: the only code that talks to the API |
| `lib` | pure logic: `payload` (Wi-Fi, vCard, mailto, tel), `scanCheck`, `previewRequest` |
| `types` | `QRConfig`, request and response types, defaults |

### Data flow

1. `PayloadForm` builds the text to encode (empty until its required fields are filled) and reports it up.
2. The URL is validated through the API (debounced). When it is valid and the design changes, `QRGenerator` waits 800 ms and asks the hook to generate.
3. The hook sends `previewRequest(config)`: at most 640 px at fast compression, always PNG. The result is shown through an object URL.
4. Download re-requests with the real size and settings and the chosen format (PNG or SVG).
5. `scanChecks(config, hasLogo)` runs on every render of the right column; it needs no network.

### Layout

Two columns on desktop (controls, then a sticky preview with the scan check). On phones the preview is pinned compactly at the top and the controls scroll beneath it.

## 4. Deployment

| Part | Where | Notes |
|---|---|---|
| Frontend | GitHub Pages | built in `deploy-frontend`; `VITE_API_URL` points at the backend |
| Backend | Render (free plan), moving to Cloud Run: see [deploy-gcp.md](deploy-gcp.md) | `render.yaml`: gunicorn with two uvicorn workers; first request after idle is a cold start, which the UI's wake-up banner covers |
| Cache | Redis | optional; used for QR bytes, presets, URL validation and rate limits |
| Local | `docker-compose.yml` | frontend :5173, backend :8000 |

The free Render plan has a small share of one CPU, so rendering cost matters more there than on a laptop. That is why previews are small and fast.

## 5. Testing and CI

| Layer | Tool | Where |
|---|---|---|
| Backend unit and integration | pytest (coverage gate 60%) | `backend/tests` |
| Type checks | mypy (`app`), `tsc` | CI `backend-test`, `frontend-test` |
| Layering | import-linter, dependency-cruiser | CI `architecture` |
| Frontend units | vitest | `frontend/src/**/__tests__` |
| Browser | Playwright with screenshot baselines | `frontend/e2e` |
| Security | gitleaks, CodeQL, dependency review, audits (advisory) | `security.yml`, `codeql.yml` |
| Conventions | PR title check, AI review | `pr-title.yml`, `claude-review.yml` |

Deploy jobs run only on `main`, after every check passes.
