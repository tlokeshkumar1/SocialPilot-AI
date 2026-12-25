# SocialPilot AI · checkpoint 01

25 December 2026. Recovery unsuccessful. Workspace and saved materials contained the two project specifications. No recoverable SocialPilot source tree, GitHub repository or implementation tracker was located. This repository starts fresh. All files listed are new. No live verification, remote push or deployment.

## Feature verification matrix

Each row gives the tested scope, source paths, dependencies and the next acceptance gate. A passing fixture verifies only the stated fixture.

| Phase | Status | Files and evidence | Remaining gate |
|---|---|---|---|
| 0 Discovery | OFFLINE_VERIFIED | docs/SPEC.md, README.md. Debian 13 x86_64, nproc 9, 9.7 GiB RAM visible, 19 GiB disk free, Python 3.12.16, Node 24.24, local Git. Used isolated loopback ports. | Inspect the actual ARM host and installed services before deployment. |
| 1 Foundation | OFFLINE_VERIFIED | backend/app/main.py, db.py, migrations/001 and 002 under versions. FastAPI, Argon2id, JWT session rotation, SQLite, PostgreSQL. Tests cover authentication, refresh replay and logout. | Single owner only. Require isolation testing before introducing another tenant. |
| 2 Permissions | OFFLINE_VERIFIED | app/policy.py and tests/test_app.py. Disabled by default, explicit blocked modes, unknown opt-in, topic list, manual takeover, local hours, stop, vacation, weekends, contact pause and revision conflicts. | Provider-scoped private chat IDs only. Add group and conversation overrides, cross-account linking and overnight schedules before expanding scope. |
| 3 Inference | OFFLINE_VERIFIED | app/ai.py and .env.example. Mock replies and HTTPX mock transport. JSON schema, timeout, 429, server errors, invalid actions, circuit opening, retries and budget exhaustion. | Obtain approval before any real request. Verify supported parameters, response format, truncation, reasoning budget, language quality and token accounting using synthetic cases. |
| 4 Processing | OFFLINE_VERIFIED | app/main.py, policy.py, worker.py. Deduplication, deterministic filtering, three approved reply snippets with optional owner summary, review actions, simulated outbox, permission recheck. | Add durable inbound claims, autonomous follow-up reminders, full retention jobs and cancellation across processes. No delivery transport. |
| 5 Telegram | IN_PROGRESS | app/providers.py, main.py. Webhook secret, private bot messages, business connection ID and can_reply, fixture grant/revocation and old event rejection. | Bot validation, API rights refresh, handling of update ID resets, time windows, connected chat selection and delivery remain unverified or absent. |
| 6 Web | OFFLINE_VERIFIED | frontend/src, vite.config.ts. React, Tailwind, Router, Query. Login, overview, inbox, contact controls, review, rules, diagnostics, settings and activity. Chromium workflow below. | Combined views. Setup and backup use CLI. Model and provider configuration remain server-side. Add full analytics, page-by-page accessibility tests, pagination and UI for time-limited pauses. |
| 7 Android | IN_PROGRESS | mobile/app, app.json. Expo Router, SecureStore, HTTPS API, inbox, review, usage, takeover, exclusion and stop. TypeScript passed and Expo exported an Android Hermes bundle. | Test on physical Android, validate SecureStore and expiry, add complete rule editing, push notifications and build a signed APK. |
| 8 Instagram | IN_PROGRESS | app/providers.py. Challenge endpoint and signed direct-message fixtures with account checks and echo filtering. | Complete professional account OAuth, review, grants, expiry, disconnect, window enforcement and official replies before enabling. |
| 9 WhatsApp | BLOCKED | providers.py denies requests. Eligibility and India-specific terms for this use are unresolved. | Verify eligible business scope, region, templates, consent and applicable AI restrictions before implementing Cloud API. |
| 10 Hardening | IN_PROGRESS | Dockerfiles, Caddyfile, compose YAML, scripts and .github/workflows/check.yml. YAML parsed and Ruff passed. | Docker absent. Verify actual Compose config, image builds on both architectures, TLS, restore drill, dependency review and failure monitoring. |
| 11 Live readiness | BLOCKED | docs/SECURITY.md. No outbound messaging method, no external credentials in source. | Separate approval for inference, each provider, public deployment and live messaging. Keep dry run until every gate passes. |

## Test ledger

- Backend regression on SQLite with mock inference, 44 passed, 0 failed and 0 skipped. One dependency deprecation warning in the preinstalled environment. Tests include English, Telugu, Hinglish, Hindi and romanized Telugu templates. Recruiter, business, unknown, ad, spam, credential and instruction-injection cases are deterministic. Arbitrary adversarial inputs and mixed-language model quality are unverified.
- A second local integration probe used temporary PostgreSQL 19 and Redis 6.2 on loopback. Alembic upgrade to 002 and downgrade to base succeeded. The database accepted 200 out of 225 concurrent attempts. A Dramatiq worker cancelled the seeded unapproved outbox record. Both services were stopped. This differs from the untested Compose versions PostgreSQL 17 and Redis 7.
- Web TypeScript and Vite build passed with bundler directive warnings. Vitest passed 1 test. One Playwright workflow covered login, saving a contact, simulation, review and approval, navigation at 375px, overflow checks and stop. After an intermittent navigation timing failure the test now waits for the Overview heading. Three consecutive final runs passed.
- Mobile type check and offline Android export passed. Native runtime, actual provider calls, real inference, production traffic, cloud costs and containers were outside this verification.
- For next session start from this archive, run README checks and keep new migrations separate. First address durable event handling and provider permission refresh. Require zero unauthorized requests, no lost exclusions and no automatic sends under restart and concurrent changes.
- Clean Python virtual environment from requirements.txt, same 44 tests passed with no warnings.
