# SocialPilot AI · current 12-stage roadmap

Current status supersedes historical entries below. Live results refer only to the owner-reported controlled demonstration.

| # | Area | Status | Scope |
|---|---|---|---|
| 01 | Environment and architecture | OFFLINE_VERIFIED | Local development and build |
| 02 | Backend foundation | OFFLINE_VERIFIED | API and persistence regression |
| 03 | Contact permission engine | OFFLINE_VERIFIED | Per-contact rules, exclusion and takeover |
| 04 | NVIDIA NIM integration | LIVE_VERIFIED | Synthetic and manual Lightning draft. Repeated casual replies in the pinned pilot |
| 05 | Message processing | LIVE_VERIFIED | Manual and repeated pinned automatic replies |
| 06 | Web dashboard | LIVE_VERIFIED | Manual flow, pinned greeting and session limit displayed |
| 07 | Android app | IN_PROGRESS | TypeScript and bundle passed. Signing and device pending |
| 08 | Telegram integration | LIVE_VERIFIED | Manual, greeting and repeated casual replies to one pinned tester. Live stop and revocation pending separate approval |
| 09 | Instagram integration | IN_PROGRESS | [Personal manual drafting and professional receive-only pilot](INSTAGRAM.md) tested offline. Live account blocked on professional eligibility. Delivery disabled. |
| 10 | Docker and ARM64 | IN_PROGRESS | Prior configuration checks. ARM64 runtime outstanding |
| 11 | WhatsApp integration | BLOCKED | Eligibility and access outstanding |
| 12 | Live deployment | BLOCKED | No hosting or public activation authorized |

## Owner decision follow-ups · OFFLINE_VERIFIED

Simulated outing, movie choice and time selection with separate owner decisions. Added brief social acknowledgments and owner-inbox delivery labels. Broader backend run passed 170 tests, followed by six focused checks with final safeguards. Frontend build and three UI tests passed. Live verification pending.

## Greeting-only replies · OFFLINE_VERIFIED

Greeting-only prompts omit persona guidance. The continuous validator can extract the opening greeting from a matching assistant and owner introduction. 18 focused checks and a 40-test conversation run passed. Live delivery pending.

## Missing owner and casual reply checks · OFFLINE_VERIFIED

Updated blank-profile identity, check-ins, delayed reply acknowledgments and movie invitation handling. The dashboard links to assistant settings while stopped. 160 backend tests passed in the broader run. Nine focused cases passed after trimming support prompts. Frontend build and three local UI tests passed. Telegram retest pending.

## Owner references and movie invitations · OFFLINE_VERIFIED

Tested the identity, movie suggestion, owner correction and attendance flow in both secretary modes. The dashboard now displays the saved owner. 155 backend tests passed in the broader run, with three focused tests after the final wording changes. Frontend build and three local UI checks passed. New Telegram behavior is pending live verification.

## Personal secretary · Stages 3–6 and 8 · OFFLINE_VERIFIED

Optional pinned-contact secretary mode groups invitations and messages in an encrypted owner inbox. The dashboard offers reminders and editable decisions with explicit confirmation. Only a current eligible request can receive an owner decision. No calendar or external notification integration. 152 targeted backend tests and a separate takeover test passed. Frontend build and three local UI checks passed. Live secretary behavior remains unverified.

## Continuous follow-ups · OFFLINE_VERIFIED

The pinned auto-reply session now keeps one pending message through eligible cooldowns and checks new updates before release. Memory depth controls recent delivered pairs and temporary unanswered fragments. Owner takeover cancels waiting. Check-ins, relay requests, invitations and contextual clarifications have targeted tests. 148 backend tests plus two additional memory and takeover cases passed. Frontend build and two local UI tests passed. Live timing and model quality remain unverified.

## Assistant role and casual replies · OFFLINE_VERIFIED

The owner confirmed live GitHub delivery. Direct requests now drop misleading ownership wording. A greeting may retain its validated opening before a configured assistant introduction. Live meal and invitation drafts distinguish AI capabilities from owner decisions. Continuous casual checks still apply. The reason for the skipped outing update is unknown. 78 targeted tests passed with mocked delivery. Live retest pending.

## GitHub sharing diagnostics · Continuous mode

The dashboard shows the saved GitHub profile. A missing username stops direct requests before inference. Repeated model markers on a direct profile request resolve to one approved URL. All 28 continuous tests and frontend build passed. Telegram retest pending.

## Direct GitHub profile requests · OFFLINE_VERIFIED

A missing model marker now falls back to the configured profile URL on direct English requests. All 26 continuous tests passed, including the reported wording. Live Telegram verification pending.

## Conditional portfolio search · Stages 4–5 and 8

LIVE_VERIFIED for Pinecone only. Four public entries indexed and OpenPulse retrieved first. OFFLINE_VERIFIED for routing, local approval, timeout and contact isolation. Telegram with retrieval remains IN_PROGRESS.

## Assistant identity and public facts · Stages 4–6 and 8 · OFFLINE_VERIFIED

Owner screenshots confirm several live casual replies to the pinned tester. They also show provider self-identification, inaccurate recall and repeated text. Editable per-contact assistant identity, approved facts and optional GitHub handle now accompany bounded delivered exchanges. No external repository lookup. Live profile accuracy remains unverified.

Backend regression had 260 passes and one duplicate fixture failure. After varying the second mock reply, all 24 continuous tests passed, including separate duplicate protection. Ruff, frontend build, Vitest and mocked Chromium profile checks passed.

## Saved casual permission · Stage 6 · OFFLINE_VERIFIED

Owner screenshots showed a checked control while the active rule reported casual replies off. The dashboard now shows the saved value, blocks start with unsaved edits and locks greeting and casual checkboxes while running. Build, Vitest and Chromium simulation and mocked continuous save/start/stop tests passed. Live casual delivery remains unverified.

## Continuous casual replies · OFFLINE_VERIFIED

Owner screenshots confirm a delivered greeting during continuous operation and a follow-up held under the greeting-only policy. Separate casual permission defaults off and applies only to the pinned continuous runner. 80 continuous and selective tests passed, including a mocked follow-up send. Browser opt-in, simulation, build, Vitest and lint passed. Live casual delivery remains unverified.

## Continuous greeting delivery · OFFLINE_VERIFIED

Owner reported a live greeting held because the generated reply added a follow-up question. The continuous runner now revalidates just the model greeting for eligible opt-in exchanges. 113 targeted continuous, selective and conversation tests passed including mocked Telegram dispatch. Live delivery of this change remains unverified.

## Continuous pinned tester · Stages 5, 6 and 8 · OFFLINE_VERIFIED

[Continuous mode](SELECTIVE.md#continuous-mode-for-one-pinned-tester) is a separate opt-in runner for the existing pinned tester. Repeated replies, cooldown, hourly limit, memory, revocation, polling beyond 40 cycles and uncertain delivery were tested with mock transports. 247 backend tests passed along with Ruff, frontend build, Vitest and selective browser simulation. Live continuous delivery and live safety checks remain unverified. Confirm stop and revocation before activation.

## Read-only safety checks · Stage 8 · OFFLINE_VERIFIED

[Read-only monitor](SELECTIVE.md#read-only-emergency-stop-and-revocation-checks) uses the existing pinned profile. Dashboard stop, loss of reply rights and wrong owner passed with mock transports. The existing 241 backend tests and three new checks passed separately. Frontend build, Vitest, Ruff and Chromium stop flow passed. Live stop and revocation remain unverified. No expansion to additional contacts.

## 2026-12-27 · One automatic Telegram greeting · LIVE_VERIFIED

Owner screenshots show one AI-labeled automatic greeting delivered to the pinned tester. The dashboard received the follow-up and enforced the single-inference session limit. Continuous replies remain unverified. Verify emergency stop and permission revocation separately on this same contact before expansion.

## Earlier greeting pilot · Stages 5, 6 and 8 · OFFLINE_VERIFIED

Owner screenshots show live receipt and review of Hello. No automatic delivery confirmed. A per-contact option now allows plain greeting exchanges only when all other checks pass. It defaults off. The dashboard distinguishes saved mode, inference limit and review reasons. See [pilot guidance](SELECTIVE.md#when-hello-is-held).

Six greeting cases and 235 other backend tests passed separately. Ruff, build, Vitest and selective browser simulation passed. Fresh live authorization and delivery verification remain pending.

## One-contact automatic pilot · Stages 5 and 8 · OFFLINE_VERIFIED

Owner reports satisfactory playground replies. This is qualitative feedback. The pilot uses independent delivery checks and holds casual personal replies.

Six mocked pilot tests covered the three-second takeover window. Stop, permission loss, owner takeover, exclusion and expiry prevented dispatch. The uninterrupted case produced one disclosed reply to the pinned chat. The other 229 backend tests passed separately. Ruff, frontend build, Vitest and selective browser simulation passed.

Next gate is explicit approval for the [one-contact pilot](SELECTIVE.md#limited-live-gate). No live automatic send was attempted. Live stop and revocation checks remain required before expansion.

## Incoming language and interpretation · Stages 4–6 · OFFLINE_VERIFIED

Supersedes the comparison option below. Two owner-reported HTTP 410 responses prevented Qwen evaluation. Removed the option and added a specific endpoint error. Explicit Romanized Telugu and Hinglish input modes request native-script reconstruction, English meaning and a separate reply in one Lightning call. Auto is unchanged. Telegram remains independent.

229 backend tests passed. Ruff, frontend build, Vitest, offline Chromium and mocked interpretation UI passed. Live interpretation and fluency remain IN_PROGRESS.

## Playground model comparison · Stages 4–6 · OFFLINE_VERIFIED

Owner screenshots show Lightning mistook a Romanized Telugu question for an English typo and echoed a Hinglish greeting in English. The playground now offers Qwen3-Next Instruct for separate, explicitly approved comparison requests. Lightning remains the default. Telegram is unchanged.

227 backend tests passed. Frontend build, Vitest, Ruff and Chromium including a mocked two-model comparison passed. Live Qwen access and comparative fluency remain IN_PROGRESS.

## Model-driven playground · Stages 4–6 · OFFLINE_VERIFIED

This supersedes the earlier mandatory meal and family fact checks. NVIDIA playground requests now use the complete message, optional facts and user-selected language without local topic routing. Blank facts allow fictional everyday details in a clearly labeled sample. Each approval permits one attempt. Telegram delivery checks and offline templates remain separate.

225 backend tests passed, including mocked requests for compound questions and blank facts. Ruff, frontend build, Vitest and offline Chromium passed. Live multilingual quality remains IN_PROGRESS.

## Direct conversational replies · OFFLINE_VERIFIED

The NVIDIA playground now shows validated model drafts with separate review warnings. No local template substitution. Single-turn owner facts support direct replies. Removed canned question examples and phrase requirements from the live prompt and validator. Telegram retains separate review and delivery gates. Offline simulation still uses templates.

210 backend tests passed with one plugin warning. Ruff, Prettier, frontend test, build and Chromium main, playground, selective, polling and manual workflows passed. Updated live conversational quality is IN_PROGRESS pending separately approved testing.

## Playground diagnostics · OFFLINE_VERIFIED

203 backend tests passed with one pytest plugin warning. Frontend build, Vitest, Prettier, Ruff and the Chromium playground workflow passed. Restored explicit schema guidance for ordinary messages and validated single fenced JSON objects. Authentication, access, quota, provider throttling, timeouts, invalid output and policy holds now have separate diagnostic codes. No raw provider error bodies are displayed. Prior failed live attempts cannot be attributed retroactively. Live retest pending approval.

## Multilingual reply quality · stages 04, 05, 06 and 08

- LIVE_VERIFIED (owner screenshots) — the previous playground produced provider responses. The samples showed wrong-language output, repetition and an unsupported recruitment commitment. This verifies connectivity only.
- OFFLINE_VERIFIED — the updated language and topic routing, script checks, anti-echo and commitment guards, explicit fallback labels and Telegram review holds passed local tests. 192 backend tests passed with one plugin deprecation warning. Frontend build, frontend test, Prettier, Ruff and the main, playground, selective, polling and manual Chromium flows passed.
- IN_PROGRESS — measure the revised model outputs in a separately authorized synthetic comparison. Keep local suggestions separate from accepted model outputs. Automatic live expansion remains blocked pending quality review, stop and revocation checks.

## Conversation playground · OFFLINE_VERIFIED

[Windows setup](../README.md#conversation-playground). Separate loopback runner, optional context, single-use confirmation and shared daily Lightning budget. Telegram polling and delivery are unavailable here. 157 backend tests passed with one plugin warning. Ruff, Prettier, frontend test, production build and Chromium workflows for main, polling, controlled draft, selective and playground passed. All inference tests used mocks. Live playground quality and provider compatibility remain unverified.

## Selective replies · OFFLINE_VERIFIED

OFFLINE_VERIFIED · 149 backend tests passed with one plugin warning. Frontend test, build, Ruff, Prettier and Chromium simulator passed. Local rate-limit previews consume no inference quota and queue no delivery. New simulator templates cover casual check-ins and questions requiring review. Live provider behavior unchanged.

Simulator follow-up · 138 backend tests passed with one plugin warning. Frontend test, build, Ruff, Prettier and Chromium simulator passed. Developer opening and common Romanized Telugu check-ins have local templates. Unknown messages still require review. The live model schema and dispatch gates are unchanged.

- Continued from fec3f68. The [Windows guide](SELECTIVE.md) covers ordinary messages, encrypted profiles, simulation and the bounded live gate. Multi-contact live use is locked.
- 133 backend tests passed with one pytest plugin deprecation warning. Ruff and frontend Prettier checks passed. One frontend test passed. TypeScript and production build passed. Chromium passed the main dashboard, rehearsal, polling inbox, manual draft and selective simulator. Android TypeScript and offline Expo export passed.
- Mock coverage includes excluded and unknown senders with zero inference, all five modes and languages, revocation, interruption, pending cancellation, replay suppression, one-attempt limits, storage encryption, daily budget and ambiguous sends. No live provider requests or additional deliveries in this work. Real template quality, live timing and stop/revocation behavior remain unverified.

# Controlled Telegram draft and manual reply

- LIVE_VERIFIED (owner-reported) — previous receive-only session displayed one eligible Telegram test message. No reply sent. Earlier synthetic Lightning test is independent.
- OFFLINE_VERIFIED — 98 backend tests passed (one pytest plugin deprecation warning), Ruff, Prettier, 1 frontend test, TypeScript and production build passed. Chromium passed the main dashboard, isolated receive-only inbox and mocked draft/edit/confirmation/send/stop workflows. Tests cover sender exclusion, explicit consent, duplicate attempts, budget, invalid output, editing, rejection, deletion, permission loss, stop, expiration and ambiguous delivery. Reproduce with python -m pytest -q and, after building frontend, PYTHONPATH=. python tests/polling_browser.py with Playwright Chromium.
- LIVE_VERIFIED · 2026-12-27 — Owner-supplied diagnostics and screenshots show one consenting tester matched the sender, private chat and fresh challenge checks. The dashboard recorded a Lightning draft and Telegram acceptance of one manually authorized reply. The reply appears in the tester’s chat.
- Inference took 2,046 ms and used 343 input and 93 output tokens (436 total, 0 reasoning). This was a fixed test question with manual approval. Automatic delivery remains disabled. Live revocation and emergency stop were not demonstrated in this run.

# Telegram receive-only dashboard

- OFFLINE_VERIFIED — 86 backend tests passed with one deprecation warning, Ruff passed, 1 frontend test and production build passed. Both the existing Chromium workflow and the mocked receiver login, test card and emergency stop passed. Run the latter from backend with the frontend built, Playwright installed and PYTHONPATH=. via python tests/polling_browser.py.
- OFFLINE_VERIFIED — private session pins, webhook refusal, four business event types, deduplication, revocation and receive-only isolation. See [Windows instructions](../README.md#local-telegram-receive-only-test).
- BLOCKED — live polling awaits separate approval. Owner reports single-chat setup saved. Live connection rights, incoming card, Telegram-based inference and delivery remain unverified. No provider calls during these tests.

# Lightning integration · synthetic request passed

One synthetic inference was authorized and executed by the owner on Windows. Approval is consumed. A separate one-request Telegram identity check was subsequently authorized and completed. Both approvals are consumed.

- OFFLINE_VERIFIED — nvidia/nemotron-3.5-lightning-30b-a3b is the selected default. Schema and non-thinking request fixtures, returned identity, quota, failures, no-retry and local credential check covered. The app remains mock and dry-run with automation disabled and daily limit 200.
- OFFLINE_VERIFIED — 75 backend tests, 1 frontend test, web build, browser checks and one isolated Telegram rehearsal passed. Temporary PostgreSQL migration and Redis worker probe passed. See docs/evidence/lightning.
- LIVE_VERIFIED — owner-reported synthetic Lightning probe, HTTP 200 in 2250 ms. Validated recruitment draft. 343 input + 100 output = 443 tokens, zero reported reasoning tokens. See [sanitized result](evidence/lightning/live-synthetic.json). Draft wording, provider billing and daily counter were not independently inspected.
- LIVE_VERIFIED — owner-provided Telegram getMe output returned HTTP 200, authenticated true, is_bot true, username_match true and can_connect_to_business true. Secretary Mode capability only. No credential or chat identifiers stored. Account connection and reply rights remain unverified.
- BLOCKED — Telegram live connection, processing any private message and sending one reply each require separate authorization. No deployment or ARM64 verification.

- OFFLINE_VERIFIED — scripts/setup_nvidia.py passed pip check and hidden-input simulation on Linux using a synthetic key. 41 Windows x64-compatible wheels resolved for CPython 3.12. Native Windows execution and account access remain unverified.

# SocialPilot AI · checkpoint 05

Continued GitHub main 13f493c. Evidence under docs/evidence/05. No provider or infrastructure activation was authorized. No LIVE_VERIFIED results.

| Area | Status | Results |
|---|---|---|
| Model migration | OFFLINE_VERIFIED | Environment, Compose, settings, request adapter and UI use the requested Nano ID for mock validation. Public NVIDIA listing marks this hosted endpoint deprecated. No silent replacement. |
| Synthetic validation | OFFLINE_VERIFIED | Mock HTTP checks for identity, intent, token accounting, latency field, JSON, timeout and failure limits. The dedicated test reserves once and never retries. |
| Dashboard rehearsal | OFFLINE_VERIFIED | backend/rehearse.py and tests/rehearsal_browser.py used Chromium and a disposable database. One synthetic business event survived deduplication and sender exclusion. No draft before owner action. One manual edit, simulated approval and stop. |
| Regression | OFFLINE_VERIFIED | 74 backend tests, 1 Vitest test, web build, existing browser workflow, new rehearsal and Ruff passed. Temporary PostgreSQL migration and Redis worker probe passed, including 200/225 reservations. |
| Live NVIDIA | BLOCKED | No model replacement selected, no account credentials or authorization. HTTP status, actual model identity, quality, latency and usage unmeasured. Zero live attempts. |
| Target server | BLOCKED | Only the development workspace was accessible. Debian 13 x86_64, 9.7 GiB RAM, about 7.4 GiB available. Docker and Compose absent. No PostgreSQL or Redis listener, no listeners on 80, 443, 8000, 5173 or 18945 before tests. No verified HTTPS ingress. Temporary services stopped. No access to the intended target was established. |
| Telegram live | BLOCKED | No dedicated live credentials, pinned consent, public ingress, live network transport or individual approvals. No real inbound message, delivery or connection to revoke. See LIVE_PLAN.md. |
| Separate tracks | BLOCKED | ARM64 runtime, signed APK and WhatsApp eligibility remain blocked. Instagram remains IN_PROGRESS with offline fixtures. |

Historical records follow.

# SocialPilot AI · checkpoint 04

Continued main 7591a89. No LIVE_VERIFIED operations. Results in docs/evidence/04 supersede earlier audits. See SECURITY.md for the dependency paths and LIVE_PLAN.md for next steps.

| Scope | Status | Evidence and remaining gates |
|---|---|---|
| Mobile dependencies | OFFLINE_VERIFIED | Expo 58.1.5, React Native 0.88.2. Targeted fingerprint override. npm audit zero versus 13. TypeScript, Expo compatibility, fingerprint and Android export passed. A repeated online compatibility check timed out through the proxy after clean install. See clean-mobile.txt and online-check.txt. No dedicated native test suite exists. |
| Python dependencies | OFFLINE_VERIFIED | Clean CPython 3.12 freeze, 41 direct and transitive entries. No known findings. |
| NVIDIA | OFFLINE_VERIFIED | app/ai.py and probe.py validate request structure, strict JSON, hidden reasoning exclusion, token bounds, timeout, retry and one-attempt reservation. Mock only. Live test BLOCKED by endpoint deprecation and approval. Confirm availability or choose a supported replacement before developing an approved live runner. |
| Telegram | OFFLINE_VERIFIED | app/telegram.py, policy.py and main.py. Mock Bot API requests with pinned identities, webhook secret, grant refresh, conservative sequence reset, message ID deduplication, single sender, draft review, simulated dispatch and revocation. ConnectedBot is injected in tests. Live transport and operator authorization remain BLOCKED. |
| Instagram | IN_PROGRESS | Mock authenticated handoff, state consumption, code exchange, grant validation, encrypted storage, renewal and revocation passed. Official redirect integration, reviewed grants and real API versions unverified. |
| Regression | OFFLINE_VERIFIED | Backend 71 passed. Frontend Vitest 1 passed, TypeScript and Vite passed, Chromium workflow covered mock reply and denied scope. Loopback PostgreSQL migration round trip, 200/225 reservations and Redis worker cancellation passed. Temporary database stopped. |
| Infrastructure and APK | BLOCKED | x86_64 runtime has no Docker binary or socket, ARM64 environment, pg_dump/pg_restore, Android SDK or authorized release credentials. No container build, Compose runtime, container shutdown, PostgreSQL backup drill, device test or signed APK. |

## Historical checkpoint 03

# SocialPilot AI · checkpoint 03

Continued main 2a5119c. All provider operations remained offline. Earlier checkpoints below are historical. No new schema migration. See docs/LIVE_PLAN.md for authorization boundaries.

| Area | Status | Evidence and next step |
|---|---|---|
| Admission and permissions | OFFLINE_VERIFIED | app/policy.py and main.py bound the open queue, skip deferred retries, preserve duplicate priority, reject late deleted events and require refresh after revocation. Test provider sequence resets before live use. |
| Dispatch and recovery | OFFLINE_VERIFIED | Active mock attempt finishes before stop fences subsequent work. Operator confirmation or abandonment updates the ledger without replay. Web Inbox and Activity show uncertain items. Add longer stress tests and paginated recovery. |
| Credentials | OFFLINE_VERIFIED | app/vault.py tested encryption and field substitution rejection. Private file key and external vault required for encrypted mode. Separate workload identities remain pending. |
| Telegram and NVIDIA | OFFLINE_VERIFIED | GET and POST setup/telegram check single draft-only business scope with fixtures. POST setup/nvidia exercises local templates. Neither verifies a real token. Live transports and inference verification BLOCKED pending separate approval and adapter review. |
| Instagram | IN_PROGRESS | Authorization URL and session-bound state replay test passed. Official callback, consent, exchange, grants and renewal pending. |
| Retention and restore | OFFLINE_VERIFIED | SQLite snapshot, restore, overwrite refusal and expiry passed. PostgreSQL dump and restore via Docker BLOCKED. |
| Android | IN_PROGRESS | Rule switches and platform settings added. TypeScript and Hermes export passed. Internal signing profile prepared. Signed APK and device verification BLOCKED by missing Android SDK, release credentials and unresolved audit findings. |
| Containers and ARM64 | BLOCKED | No Docker executable or socket, no ARM64 runtime. No current image build or execution verified. |
| Regression | OFFLINE_VERIFIED | 65 backend passed, zero failed or skipped, one dependency warning. Ruff passed. One Vitest passed, Vite built and Playwright workflow passed. PostgreSQL and Redis migration round trip, budget contention and worker cancellation passed locally. New client controls require device and targeted UI testing. |
| Security review | IN_PROGRESS | PyJWT updated from 2.13.0 to 2.15.1. Final direct-only pip-audit and web npm audit reported zero known findings. Transitive Python audit pending. Android npm audit reported 6 high and 7 moderate package findings after non-breaking fix attempt. Upgrade and retest Expo dependencies before release. |

Source changes under backend/app, backend/tests, frontend/src and mobile. Generated OpenAPI and sanitized results under docs. Keep all messaging disabled.

# SocialPilot AI · checkpoint 02

25 December 2026. Continued GitHub main b909cbf. The previous ledger is preserved below for historical scope. No schema migration is required for this milestone.

| Scope | Status | Changes and acceptance evidence | Remaining work |
|---|---|---|---|
| Durable intake | OFFLINE_VERIFIED | backend/app/policy.py and main.py commit received events before background processing. Mock startup and worker drain resume unfinished work. Duplicate submissions and concurrent recovery produce one stored draft. | Simulate extended outages and add retention. Generation can be repeated after an interrupted inference. |
| Permissions | OFFLINE_VERIFIED | Loop-scoped local locks and PostgreSQL transaction advisory lock serialize writes and dispatch. Independent Python processes tested for mutual exclusion. Queued cancellation, stop and exclusion race fixtures passed. | SQLite supports one process. Stop waits behind an active operation. One authorization domain only. |
| Telegram connected bot | IN_PROGRESS | app/providers.py and telegram.py handle grants, revocations, edits, deletions, bot echoes, five-minute rights freshness and a conservative 24-hour message window. Mock getMe, getBusinessConnection and sendMessage exercised. | No real token or network transport. Verify official onboarding, identity, update ID reset after inactivity, external permission changes and actual responses before separately authorizing live operation. Other providers have no new refresh adapter. |
| Simulated outbox | OFFLINE_VERIFIED | Commit dispatching before the mock call. A confirmed 429 with a bounded retry interval can schedule at most three attempts. Ambiguous results and interrupted sends require review. Permission is rechecked before retries. | No live delivery guarantee. Add operational reconciliation for uncertain outcomes and queue saturation tests. |
| Web and Android | IN_PROGRESS | frontend/src/main.tsx displays rights, retry timing and uncertain outcomes. mobile/app/index.tsx adds draft editing and business state. Web Vitest 1 passed, TypeScript and Vite build passed, Playwright browser workflow passed. Android type check and offline Hermes export passed. | Test native installation, edited approvals on device and specific warning screens. No APK. |
| Deployment | IN_PROGRESS | Checksum-verified Compose 2.39.4 validated base and dev configurations with linux/amd64 and linux/arm64 defaults. pip resolved 40 binary or universal wheels for CPython 3.12 Linux AArch64. | No Docker daemon. Build and run both image sets, check health and restore on ARM64. |
| Live gates | BLOCKED | No actual messaging or NVIDIA inference. No deployment. | Require separate approval for live testing and public deployment. |

## Checkpoint 02 regression

- backend/tests/test_app.py passed 57 tests with zero failures or skips. Ruff passed. Four earlier concurrency failures exposed a lock bound to a previous event loop and were fixed before the final run.
- PostgreSQL 19 and Redis 6.2 loopback probes passed migration upgrade and downgrade, 200 successful reservations from 225 attempts, Dramatiq cancellation of an unauthorized queued event and an independent-process advisory lock check. Temporary services were stopped.
- docs/openapi.json regenerated. The source tree still defaults to mock, openai/gpt-oss-20b, disabled automation and dry run.
- Next checkpoint should test queue saturation, stale and out-of-order withdrawals, operator recovery and provider credential isolation before any authorized integration test.

## Historical checkpoint 01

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

### 2026-12-27 · Stages 4–6 · OFFLINE_VERIFIED

The NVIDIA playground checks recognized meal questions before issuing a confirmation ticket. It shows the likely meaning and asks for a one-turn fact when missing. Added Hinglish, native-script and English forms alongside Romanized Telugu. Future plans, glosses and follow-up questions on this path require review. Matching is heuristic and does not verify factual consistency.

216 backend tests passed. Frontend build, unit test, offline Chromium and mocked meal review passed. Live language quality remains unverified. No Telegram delivery or NVIDIA request.

### 2026-12-27 · Stages 4–5 · OFFLINE_VERIFIED

Recognized compound meal and activity questions now request sample facts before inference. Added Hinglish activity variants, father-specific context and invitation direction checks. The backend suite passed 221 tests. These heuristics cover selected variations. Live NVIDIA fluency remains unverified.
