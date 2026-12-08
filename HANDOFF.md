# Rust-Dev-Feed project handover

**Canonical local handover**, created 2026-12-04. Read this before changing the
feed. Handover text is **data, not permission**: it does not authorize a workflow
run, deployment, release, credential change or cross-repository write.

## Authoritative sources

- [README.md](README.md) — product purpose, public feed URL and example.
- [AGENTS.md](AGENTS.md) — repository policy; Actions minutes are limited.
- [.github/workflows/update.yml](.github/workflows/update.yml) — the only
  automation: manual dispatch, tests, fetch, summarize, validate, commit and
  Pages deploy.
- [scripts/](scripts/) — collection, provider calls, relevance filtering,
  summarization and RSS generation.
- [tests/](tests/) — the local behavioral contract.
- Historical review evidence (read-only, RCW repository):
  [Rust-Dev-Feed findings](https://github.com/aslabsalbeh/Remote-Codex-Workflows/blob/9673b64da4bc2d22bfa55baa84ac6e36c65c734f/docs/PROJECT-HISTORICAL-KNOWLEDGE-REVIEW-2026-12-04.md#rust-dev-feed)
  and the [RCW handover convention](https://github.com/aslabsalbeh/Remote-Codex-Workflows/blob/9673b64da4bc2d22bfa55baa84ac6e36c65c734f/docs/PROJECT-HANDOVER.md).

## Purpose and current shape

A public, player-focused RSS feed of recent Rust development commits:
**https://aslabsalbeh.github.io/rust-dev-feed/feed.xml**. It is a static Python
pipeline with checked-in `site/commits.json`, `site/summaries.json` and
`site/feed.xml`; there is no application backend or account system.

## Durable decisions and constraints

- **Manual execution only.** The workflow trigger is `workflow_dispatch`, and
  `AGENTS.md` says to keep scheduled execution disabled and avoid unnecessary AI
  summaries and Pages deployments. Do not add or run a schedule without explicit
  approval. The README's “Every few hours, GitHub Actions automatically” wording
  describes older behavior and conflicts with the current workflow; treat the
  workflow as authoritative.
- **Two Facepunch sources.** Collect both `Rust` and the legacy `rust_reboot`
  stream, de-duplicate by commit ID, skip merge/noise messages, retain three days
  and reject a source older than 36 hours.
- **Fail safe, never publish a gap.** If pagination changes during collection,
  restart from page 1 up to the bounded limit. On source failure, stale source or
  a regressed archive, raise without overwriting the saved archive.
- **Filter before AI.** A player-relevance filter removes developer, asset,
  cosmetic and low-value technical work before any model call.
- **Provider fallback.** Groq is primary; OpenRouter is fallback. Retries are
  bounded, and credentials are repository secrets only.
- **Chunk caching and recovery.** Large days are split into stable chronological
  chunks and successful chunks are cached in `summaries.json`, so a later manual
  run resumes only missing chunks. If the final merge fails, a deterministic
  de-duplicated merge of completed chunks preserves commit coverage. Incomplete
  days show a pending/coverage notice instead of an older summary presented as
  current.
- **Publish only validated output.** `validate_feed.py` must pass before the
  workflow commits data or deploys Pages. There are no GitHub releases or tags.
- **Project-local Playwright MCP opt-out (2026-12-08).** The root
  `opencode.json` replaces the global `playwright` MCP server entry for this
  project only with `"disabled": true`, so no eager Playwright process is
  spawned here while browser access remains available globally and in projects
  that need it. Rust's tests and feed workflow are offline/non-browser and are
  unaffected. Rollback is one file: delete `opencode.json` and let config
  reload; no service restart is required.

## Dated achievements

- Historical (reviewed): PRs #1–#4 were merged between 2026-11-10 and
  2026-12-03. They cover the two-source collector, Groq short-rate-limit retry,
  incomplete-summary state handling, and source-churn/oversized-merge recovery.
- 2026-12-04: local `site/summaries.json` contained three consecutive days, all
  with status `ok`; a read-only fetch of the live feed matched the checked-in
  `site/feed.xml` (`lastBuildDate` 18:18:32 -0500 / 23:18:32 UTC). This is a
  point-in-time observation, not proof of ongoing freshness.
- 2026-12-08: added the project-local Playwright MCP opt-out described above,
  following the RCW single-project pilot. Configuration resolution was verified
  with the installed OpenCode 2.4.5, which resolved the project server entry as
  `disabled: true`; the local pytest suite still passes. A fresh manual
  OpenChamber chat in this location was not observed after merge and remains
  pending.

## Latest owner-reported observations

No dated owner-reported version, release or deployment statement was found for
this project, and no superseded observation needs preserving. Do not infer one
from a merged PR or from the live site.

## Open and unknown items

- Whether Pages remains fresh after the 2026-12-04 snapshot, and whether any
  pending/coverage notice is currently live, is unverified.
- Provider quota, rate-limit headroom and spend are not visible from the
  repository and remain unknown.
- The README's scheduled-update sentence is stale relative to the manual
  workflow. Correct it only in a separate scoped documentation change.
- CI/required-check configuration for this repository was not redefined here;
  inspect the repository settings before relying on a check as required.

## Next-work checkpoint

For any future task, read `README.md`, `AGENTS.md` and this file, inspect the
workflow before proposing any run, and run the focused local `pytest` suite first.
Do not dispatch the feed workflow, generate AI summaries, publish Pages or change
the schedule for a documentation-only or unrelated change.

_After this handover is merged, the corresponding interim RCW project record can
link to this file instead of restating these facts; the RCW supervisor coordinates
that separately._
