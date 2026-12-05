# QR Studio: agent rules

- Read docs/architecture.md and docs/rules.md before changing code.
- Backend layering: `main -> (api | middleware) -> services -> core`. Services render; routes only validate, call one service and map the result.
- Frontend layering: `components -> hooks -> services -> (lib, types)`. Components never import the API client; axios lives only in `services/qrClient.ts`.
- PNG and SVG are two renderers of one `QRConfig`. A new style or eye option goes into both, with a test.
- Caller mistakes are 4xx, never 500. The encoded text is encoded verbatim and is never logged, evented or HTML-escaped.
- Anything interpolated into SVG is validated first. Uploaded logos are re-encoded through Pillow, never embedded raw.
- Pure logic lives in `frontend/src/lib` with a unit test. A bug fix starts with a failing test.
- Commits: Conventional Commits, scope from the closed list in docs/rules.md; PRs are squash-merged and the PR title is the commit.
- Every GitHub Action is pinned by commit SHA.
- Before finishing:
  - backend: `cd backend && pytest -q && mypy app && lint-imports`
  - frontend: `cd frontend && npx tsc --noEmit && npx vitest --run && npm run arch`
