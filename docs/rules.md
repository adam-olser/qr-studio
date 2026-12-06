# QR Studio: rules

Every rule names what enforces it. A rule enforced only by review is a smell: promote it to a check when it is broken twice. Rules marked **advisory** or **review** are known gaps, listed honestly in §4.

## 1. Commits and pull requests

- **Format:** Conventional Commits, `<type>(<scope>): <subject>`. Types: `feat`, `fix`, `refactor`, `perf`, `test`, `docs`, `build`, `ci`, `chore`, `revert`.
- **Scopes (closed list):** `api`, `generator`, `ui`, `e2e`, `ci`, `deploy`, `deps`, `docs`.
- **Subject:** imperative, lower-case start, no trailing period. The body says why, not what.
- **History:** `main` is linear. PRs are squash-merged, so the PR title is the commit message. Branches are short-lived, named `<type>/<short-desc>`.
- **Never commit:** `.env*`, keys, dumps, build output.

## 2. Rules

| # | Rule | Enforced by |
|---|---|---|
| **Structure and layering** | | |
| 1 | Backend dependency direction is `main -> (api, middleware) -> services -> core`. One known exception: `core/abuse_protection` imports `services/webhook_lab`; move `webhook_lab` into `core` when next touched. | CI `architecture`: import-linter (`backend/.importlinter`) |
| 2 | `services` never import `fastapi`, `starlette` or `redis` directly. (`core/exceptions` imports `fastapi`, and services reach it indirectly; allowed for now.) | import-linter |
| 3 | Frontend direction is `components -> hooks -> services -> (lib, types)`. `lib`, `types` and `components/ui` are leaves. No cycles. | CI `architecture`: dependency-cruiser (`frontend/.dependency-cruiser.cjs`) |
| 4 | `axios` is imported only by `services/qrClient.ts`. Known exception: the health probe in `QRGenerator` uses global `fetch` (it needs its own retry and abort handling). | dependency-cruiser for axios; **review** for `fetch` |
| 5 | Routes and components are thin: validation at the boundary (pydantic and field validators), rendering in services, server data through hooks. | review |
| **Errors and input** | | |
| 6 | Caller mistakes are 4xx, never 500: raise `ValidationError` or `BadRequestException`; the handler in `core/error_handlers` is the only place exceptions become HTTP. | tests (`test_generate_form_bad_input_is_422_not_500`, `test_oversized_payload_is_422_not_500`) |
| 7 | Error responses use one shape: `{message, error_code, details}`. | route tests |
| 8 | The encoded text is encoded verbatim: never HTML-escaped, never altered beyond removing null and control characters. | `test_encoded_url_keeps_query_string_intact` |
| **Rendering** | | |
| 9 | PNG and SVG are two renderers of one `QRConfig`. A new module style or eye option is implemented in both. | SVG tests parametrized over every style; **review** for new options |
| 10 | Eyes keep the 1:1:3:1:1 finder proportions whatever their shape. | `test_eyes_keep_finder_proportions` |
| 11 | CPU-bound rendering runs off the event loop (`asyncio.to_thread`). | **review** |
| 12 | The live preview is small and fast (`previewRequest`: at most 640 px, compression 1); downloads use the user's own settings. | `previewRequest` unit test, e2e |
| 13 | Anything interpolated into SVG is validated first (colors by `validate_color`, numbers by schema). Uploaded logos are re-encoded through Pillow, never embedded raw. | validator tests, `test_logo_is_reencoded_as_a_plain_png...` |
| **Security and logging** | | |
| 14 | Events to Webhook Lab carry metadata only, never the encoded text or exception messages. | `tests/integration/api/test_qr_events.py` |
| 15 | No secrets in the repository; `env.example` holds placeholders only. | CI `security`: gitleaks |
| **Testing** | | |
| 16 | Backend tests live in `tests/unit` and `tests/integration`; frontend tests in `__tests__` beside the code; browser tests in `frontend/e2e`. | convention |
| 17 | No skipped tests and no `.only` for in-scope behavior. | **review** (see §4) |
| 18 | A bug fix starts with a failing test. | **review**, and the AI reviewer is told to ask |
| 19 | Screenshot baselines: `darwin` is generated locally; `linux` is taken from the CI run's own screenshots, never from a local render. | CI `e2e-test` |
| **Dependencies and supply chain** | | |
| 20 | Every GitHub Action is pinned by commit SHA with a version comment. | CI `architecture` |
| 21 | Production dependencies have no known high or critical vulnerability. | CI `security`: `npm audit --omit=dev --audit-level=high` and `pip-audit`, both blocking |
| 22 | A new dependency needs a one-line justification in the PR. | PR template, review |
| **Process** | | |
| 23 | Conventional Commits with a scope from the closed list; the PR title is checked because it becomes the squash commit. | CI `pr-title` |
| 24 | One logical change per PR, about 400 changed lines at most (snapshots and lockfiles excluded). | review |
| 25 | A change to a rule edits this file in the same PR. | review |
| **Frontend** | | |
| 26 | Pure logic (payload builders, scan checks, request shaping) lives in `src/lib` with a unit test; components only render. | dependency-cruiser (`lib` is a leaf); review |
| 27 | Interactive elements are real buttons and inputs with accessible names; icon-only buttons and sliders carry `aria-label`. | e2e role-based queries; **review** |
| 28 | `types/qr.ts` mirrors the API fields, and its defaults equal the backend's. | **review** |

## 3. Automated review

`claude-review` runs an AI review on each non-draft PR from this repository. It reads `CLAUDE.md` and this file, and comments only on bugs, rule violations (quoting the number), security problems and untested behavior changes. It never pushes and cannot run the PR's code. Setup (repository owner): run `claude setup-token` (Claude Pro or Max), save the result as the `CLAUDE_CODE_OAUTH_TOKEN` secret and install the Claude GitHub App. Reviews draw on that subscription's usage. Until the secret exists the workflow skips itself.

## 4. Known gaps

- **Dev-only dependencies are not audited.** `npm audit` still reports findings in the test and build toolchain (vitest 0.34 / vite 5: `tinypool`, `esbuild`, `glob`, `minimatch`). They never ship; upgrade vitest and vite together, then audit without `--omit=dev`.
- **Dependency review is advisory.** It needs the repository's dependency graph, which is currently off (Settings > Advanced Security). Enable it, then remove `continue-on-error` in `security.yml`.
- **Skipped tests (rule 17)** are not machine-checked. A `pytest.ini` with the wrong section header made pytest ignore its own config and silently skip 54 async tests (fixed in #7). Candidate check: fail on `PytestUnhandledCoroutineWarning` and on any skip.
- **No frontend lint or formatter, and no Python formatter.** `tsc` and `mypy` are the only static checks beyond the layering rules.
- **`POST /api/v1/qr/generate` cannot succeed** (a body model plus a file parameter makes FastAPI require a multipart `request` field); only `/generate-form` works.
- **Branch protection** is not configured. Recommended: require `architecture`, `backend-test`, `frontend-test`, `e2e-test`, `pr-title` and `secrets`; squash-merge only; linear history; no force-push.
