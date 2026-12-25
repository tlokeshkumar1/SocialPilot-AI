# Controlled integration plan

This is a future test procedure. Live actions need separate approval. The current Telegram transport cannot send and the NVIDIA setup endpoint always uses a mock. Keep production data out of this exercise.

## Preparation

1. Start from the verified commit on an isolated machine. Use the README local setup, a fresh database, a single owner, no registered webhooks, no pending events, no scheduled worker and no real history. Leave LLM_PROVIDER=mock, NVIDIA_MODEL=openai/gpt-oss-20b, AUTOMATION_ENABLED=false and DRY_RUN=true. Check the dashboard and press emergency stop once to confirm that pending work is cancelled. Clear stop only on an empty test database.
2. Review docs/SECURITY.md. Use the private vault and distinct disposable provider credentials. Never submit credentials through chat, source control or mobile. Keep Android disconnected until its dependency findings are resolved. Recheck official account terms and charges. Confirm backup and rollback before adding access.
3. Run the offline suite. Authenticate as owner. Under /api/v1 call POST setup/nvidia to confirm model selection and local structured output. GET setup/telegram lists requested update types and the relative webhook path. Neither registers anything.

## NVIDIA only

4. Obtain written approval for exactly one synthetic NVIDIA request and the applicable cost. Confirm account entitlement at https://build.nvidia.com/openai/gpt-oss-20b/build and the current API contract at https://docs.api.nvidia.com/nim/reference/llm-apis . Use an isolated one-shot command with a separate test database and no provider connections. Do not change the shared defaults.
5. Only after approval, unlock the dedicated NVIDIA key in that process, instantiate app.ai.Nim with approved test settings and use app.db.count for an atomic UTC daily limit of one. The reservation callback must deny all retries. Submit only a synthetic recruiter question such as “Could we discuss a developer vacancy?” No personal chat history. Verify structured JSON, English draft, approval required, no promises and one reservation. Record only status, latency and usage. Stop on any failure, redaction issue or quota discrepancy. Remove access and restore mock mode.

## Telegram only

6. Get consent for one named private test chat and separate approval for live connection checks. Configure a dedicated bot through BotFather with business connection capability. Restrict connected account permissions to the single chat and minimum reply rights. Compare getMe and getBusinessConnection against the expected bot and owner. See https://core.telegram.org/bots/api and https://core.telegram.org/bots/features .
7. Before live traffic implement and review the production adapter. Require a persistent server-side single-chat allowlist, authenticated identity binding, stale grant rejection, tested timeouts and an independent outbound kill switch. Current setup is a preflight snapshot only. Keep mock inference. Set only business in rules.platforms, unknown false and DRAFT_ONLY for the authorized numeric business chat ID. Rehearse a signed-secret fixture grant and POST setup/telegram with test_chat as a decimal string. Expect registered=false. Confirm a second allowed chat fails preflight.
8. After separate authorization for a public HTTPS endpoint and webhook registration, expose only the Telegram webhook route behind limits with logs redacted. Use setWebhook with a unique secret token and just the four listed business updates. Verify getWebhookInfo. Never expose the owner dashboard. Recheck rights and preflight with verified live metadata.
9. Ask the consenting tester to send one synthetic message. Expect one draft and zero sends. Replay a synthetic duplicate locally and verify no additional draft. Test exclusion, revocation and emergency stop with fixtures. Never combine live NVIDIA and Telegram data without new consent.
10. A real outbound test is a different approval. Require exact recipient, approved AI-disclosed text, a single-use authorization, fresh rights and valid reply window. If authorized later, use a reviewed one-message tool without enabling global automation. Stop on ambiguous response, check chat history and use operator resolution without resending.
11. Stop, deregister the dedicated test webhook, revoke the test connection and keys, remove temporary ingress and erase synthetic history. Verify mock mode, dry run, no pending work and zero unexpected sends. Record redacted outcomes only.
