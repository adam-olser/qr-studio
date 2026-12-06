## What and why

<!-- The PR title becomes the squash commit: `type(scope): subject`. Scopes: api, generator, ui, e2e, ci, deploy, deps, docs. -->

## Definition of done

- [ ] A bug fix has a test that fails without the fix; a behavior change has a test
- [ ] Backend: `pytest`, `mypy app` and `lint-imports` pass. Frontend: `tsc`, `vitest` and `npm run arch` pass
- [ ] Caller mistakes return 4xx; the encoded text is not logged, evented or HTML-escaped
- [ ] A new style or eye option is implemented in both the PNG and the SVG renderer
- [ ] UI changes: screenshots updated (darwin locally, linux from the CI run) and keyboard / screen-reader use checked
- [ ] New dependency justified in one line below
- [ ] `docs/rules.md` or `docs/architecture.md` updated if a rule or the structure changed
