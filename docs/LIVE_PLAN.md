# Lightning demonstration · synthetic request complete, Telegram paused

NVIDIA lists nvidia/nemotron-3.5-lightning-30b-a3b and structured output at https://build.nvidia.com/nvidia/nemotron-3.5-lightning-30b-a3b . The prototype listing does not verify this account's entitlement, quota or price. The request uses the chat completions endpoint, non-streaming JSON schema from app.ai.Result, enable_thinking=false and 256 output tokens. The published example uses a larger budget with thinking on. The owner reported one validated synthetic response with this model ID. See evidence/lightning/live-synthetic.json. No silent fallback.

## Completed NVIDIA test

The single approved test has been used. Do not rerun it or reset the reservation. Keep the application in mock mode. Any processing of a Telegram message needs separate consent and approval.

## Telegram preparation

Use the verified @BotFather on Telegram. Create a new dedicated bot with /newbot and enable connected business or Secretary Mode under its settings if available. Store its token via python -m app.vault telegram_bot_token. Do not register a webhook yet. Do not connect the personal account if the client cannot restrict access to the one consenting private chat. No live adapter is armed. The first outbound approval must contain the final text and exact intended recipient in a private session. End the test by removing the connection and webhook and revoking the dedicated token.

## Rehearse now

1. Run the README development setup on loopback. In Contacts enable only demo:visitor in DRAFT_ONLY. Simulate a synthetic hiring enquiry, review it in Approvals and approve the simulation. Check Activity. In Connections try Test mock reply. Check Telegram scope should refuse a missing grant.
2. From backend run python -m pytest -q -k "connected_demo or probe_once or instagram_lifecycle". The connected bot fixture exercises an isolated grant, identity mismatch, webhook configuration, a sequence reset, two senders, duplicate updates, a single reviewed draft, one simulated delivery and revocation. The synthetic inference fixture reserves once and denies a repeat. No external credentials are required.

## One Telegram conversation

1. Obtain explicit approval for live bot verification and consent from exactly one private test contact. Document the allowed account, numeric sender and bot IDs privately. Use a dedicated BotFather bot with connected business capability. Restrict access to that chat. Verify getMe and getBusinessConnection against pinned identities and can_reply. See https://core.telegram.org/bots/api .
2. Review and implement an isolated network adapter before activation. ConnectedBot currently constructs official requests exclusively through mock HTTP. Preserve pinning and the final policy check. Never log token-bearing URLs. Select only business in Rules, unknown off, DRAFT_ONLY for one business chat, no other grants. Check emergency stop and revocation with fixtures.
3. Only after separate public ingress approval expose the single HTTPS webhook path. Register the four approved update types and unique webhook secret, verify getWebhookInfo and the secret header. Confirm the one-contact preflight under Connections. With mock inference ask the tester for one non-sensitive inbound message. Require one draft and zero sends.
4. Obtain separate consent for this text leaving the messaging system and explicit approval for one additional NVIDIA call. The synthetic budget above does not cover it. Generate a draft, review manually and record the final text and recipient in the private test session.
5. For one real send obtain separate explicit approval of the final text and recipient. Use a single-use dispatch authorization tied to the event and reviewed content. Check stop, exclusion, identity, connection, current rights and the 24-hour window again immediately before sending. No automatic retry. Inspect chat history on uncertainty. The current approval button only simulates.
6. Stop, remove temporary webhook and ingress, revoke test credentials, remove grants, purge test data and confirm no queued work. Keep only redacted results. No global automation.
