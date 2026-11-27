# Private AI Document Assistant

## Start here

- Read [README](README.md), the [architecture](docs/design.md), the [design review](docs/design-review.md) and the [development tracker](docs/development-tracker.md) before changing behaviour.
- Use the [roadmap](docs/roadmap.md) for phase gates and customer rollout. Use the tracker for current status. Follow the task the user authorized.
- Preserve the single-user, loopback deployment until a shared deployment is explicitly approved and designed.

## Work with the repository

- Keep `app.py` thin. Assemble dependencies in `assistant/main.py`. Keep HTTP, document parsing, retrieval, model calls and persistence in their own modules.
- Reuse the existing scan and index publication flow for imports, folder switches and refreshes. Treat source removal, version changes, concurrent requests and interruptions as normal cases.
- Keep originals, uploads, SQLite files and sidecars, indexes, profiles, history, secrets and customer data under ignored storage. Use fictional or explicitly approved, redacted fixtures. Keep document text, prompts and answers out of default logs.
- Preserve stable source links for answers and distinguish cited passages from retrieved candidates. Handle insufficient evidence explicitly. Keep feedback as an evaluation signal.
- Use short, reviewable edits and preserve existing CLI and HTTP behaviour unless the requested change requires a contract update. Document migrations and recovery for persistent-data changes.
- Keep customer-facing claims tied to measured behaviour. Confirm current commercial terms and model distribution rights before ship decisions. Obtain authorization before external publishing, outreach or transfers of user data.

## Verify and hand off

- Run `uv run --locked python -m unittest discover -s tests -v` and the Ruff checks in the README. Add targeted regression coverage when changing refresh, removal, storage, uploads, isolation or citation behaviour. Use temporary folders for destructive scenarios.
- For UI, lifecycle or model changes, exercise the normal browser or HTTP flow where possible. Record hardware, model and mode for benchmarks. Separate synthetic, mocked and live results.
- Update the matching tracker rows with status, evidence, remaining work and date. Mark an item verified only when its acceptance checks are met. Update the README, API contract or runbook when affected.
- Summarize changes, test results and unresolved limitations. Preserve local user changes and private data.
