# Stage 09 · Instagram

## Personal, Creator and Business manual drafts

Use the standard dashboard under Connections → Instagram · Manual draft. Leave INSTAGRAM_RECEIVE_ONLY=false. No Meta login is needed. Paste previous incoming messages from the same chat if relevant, then the latest DM. Confirm permission before generating. Review and copy the reply into Instagram yourself. Clear the fields before switching contacts. The app records no chat history for this mode. Emergency stop blocks generation. LLM_PROVIDER=mock produces offline samples. For real drafts set LLM_PROVIDER=nim with the existing NVIDIA credential and set INSTAGRAM_OWNER=Lokesh. Eligible text is shared with NVIDIA. No Pinecone lookup, inbox monitoring or sending occurs in manual mode.

## Creator and Business receive-only pilot

The standard API dashboard supports a single Instagram professional account per installation. The Telegram selective runner is separate. Use an isolated database and vault for this pilot. Changing global rules cancels open drafts. Keep the Telegram context, live emergency stop and revocation checks outstanding.

## Before connecting

1. Use a Creator or Business test account and an app configured for Instagram Login. A Personal account is ineligible. Confirm the app role, tester consent and access to instagram_business_basic and instagram_business_manage_messages. See [Meta's Instagram collection](https://www.postman.com/meta/instagram/collection/6yqw8pt/instagram-api).
2. Provision a private owner dashboard and an HTTPS callback page you control. Register its exact URL and suppress query logging, referrers and third-party resources there. The owner pastes the returned URL into Connections in the original session within five minutes. Never paste it into chat. The existing callback endpoint is an authenticated POST, not a public browser landing page.
3. Expose only GET and POST /api/v1/webhooks/instagram via HTTPS to Meta. Limit request sizes, suppress query logging and configure the messages webhook and matching verification token. Do not expose the rest of the dashboard.
4. Set INSTAGRAM_APP_ID, INSTAGRAM_ACCOUNT (numeric professional ID), INSTAGRAM_REDIRECT, INSTAGRAM_GRAPH_VERSION (the version configured in Meta, formatted like vNN.0), INSTAGRAM_OWNER and optionally INSTAGRAM_ASSISTANT. Keep DRY_RUN=true and AUTOMATION_ENABLED=false. Configure PILOT_MASTER_FILE and PILOT_VAULT per the existing vault setup. From backend run python -m app.vault separately for instagram_client_secret, instagram_secret (webhook signing secret) and verify_token. Never commit credentials. Enable INSTAGRAM_RECEIVE_ONLY=true only in this isolated pilot. Restart the standard app.main:app service. Leave LLM_PROVIDER=mock for first checks.
5. In Connections complete login and subscribe to messages. In Contacts save a consenting sender as instagram:<numeric Instagram-scoped sender ID> with DRAFT_ONLY. Obtain the ID from a controlled test event in Meta. Enable Instagram under Rules. Unknown contacts remain blocked even when the shared unknown setting is on. Check the emergency stop state.
6. Send a test text from the selected account. Inspect Inbox and Approvals. Approval is local only. Verify exclusion and emergency stop before testing with NIM. Confirm the owner consents to processing by NVIDIA before enabling the existing NIM settings.

## Data boundaries

Memory uses up to six earlier incoming texts for the same contact when enabled. Simulated approvals never count as delivered replies. A separate installation is required when changing the professional account. Signed, non-echo text events must be less than 24 hours old. Attachments and message deletions are unsupported. Stop processing on loss of consent and revoke the connection. Remote revocation detection is pending.

Optional portfolio retrieval uses PINECONE_HOST and PINECONE_API_KEY with the existing public-v1 index. Pin INSTAGRAM_KB_SENDER separately and set INSTAGRAM_KB_FILE to a JSON object mapping approved topic names to exact public facts already indexed. Missing configuration skips retrieval. Only matching approved records can enter drafts. No provisioning or chat indexing is performed.

## Release gates

Live OAuth, token renewal, subscription, signature validation with real payloads, account access review and end-to-end DM intake are unverified. Test on a professional account before enabling any outbound work. Real delivery, automated replies, owner decision handling, continuous verification and mobile integration remain pending. Do not infer delivery from local approval.

## Unified Login · Render live listener for the Soul In Frames pilot

Use the existing SocialPilot Render service and Creator account only. Run one worker. The public callback verifies the original Meta signature before handing a live batch to a waiting local listener. Requests for a batch require a short-lived, single-use proof generated with the app secret. Render keeps no inbox. A disconnected listener, a busy inference call, concurrent batches, a restart or a timeout can lose events. This is a test setup. An authenticated listener receives the signed batch, including any other senders in it. The local process verifies the signature and account again and filters senders before persistence or inference.

1. From the project root, run `cd frontend`, `npm ci`, `npm run build`, then `cd ../backend`. Install requirements in the existing virtual environment.
2. Run `.\.venv\Scripts\python.exe instagram_pilot.py` for mock drafts or append `--nim` for eligible real NVIDIA requests with tester consent. Use a separate terminal without PILOT_VAULT. The pilot uses its own quota counter, so account for other installations sharing the key. Keep secrets out of Git. Use the hidden prompts.
3. Open http://127.0.0.1:18947/ and use the password created on first launch. From the consenting test account send the exact terminal PAIR code privately to @soulinframes535 within five minutes. Each launch requires fresh pairing. Wait for the terminal to confirm the contact.
4. In Rules enable Instagram drafts and optionally memory. In Contacts save the printed instagram:ID in DRAFT_ONLY. Send a new text and check Approvals. Without --allow-send, approval records a local decision only. Copy the reviewed reply into Instagram manually. Ctrl+C stops the listener. Emergency stop blocks new drafts and cancels pending ones.
5. Local review data persists under ~/.socialpilot-instagram/pilot.db. Protect that directory. Retention cleanup runs on pilot startup. The optional public portfolio retrieval settings above apply. Live NIM, real sender pairing and manual review still require an end-to-end check.

## Opt-in Instagram delivery on the paired Windows pilot

The local process owns outbound delivery. Render remains the signed receive-only bridge and does not need the messaging access token. Use a single pilot process. Live sending is off by default. Real delivery with this account and token still needs verification.

1. Build the frontend again after pulling changes. Stop the old local process. From backend run `.\.venv\Scripts\python.exe instagram_pilot.py --nim --allow-send`. Enter the app secret and the Creator account's messaging access token at their separate hidden prompts. Keep credentials out of Git, terminal commands, screenshots and logs.
2. Unified Login defaults to graph.facebook.com. Use `python instagram_pilot.py --check-token` for a read-only account check. The live launcher repeats it before enabling sends. Use `--instagram-graph` only with legacy Instagram Login credentials. Reading the account does not verify send permission. Check the token's supported host and messaging grant in Meta before testing. No automatic host fallback is attempted.
3. Pair again using the full PAIR line. Keep the consenting tester in DRAFT_ONLY. Enable Instagram in Rules. Send a new message. Earlier drafts remain dry runs. In Approvals review or edit the new draft, choose Approve & Send, verify the recipient and AI label, and confirm once. Reject and Ignore do not send. Invitations and relay requests matching secretary rules are grouped separately for owner review.
4. A sent result means Meta returned a message ID and the expected recipient. Verify actual receipt from the tester account. On uncertain, check Instagram before resolving in Activity. A timeout, crash after reservation or unexpected response is never retried automatically. Failed requests require investigation. The pilot limits replies to the original 24-hour window and rechecks local permission before dispatch. Stop blocks new sends, cancels pending work and disarms sending until restart. It cannot recall an in-flight request.
5. Only after a successful manual test and explicit tester consent, adding `--auto-greetings` and selecting AUTO_REPLY permits the fixed greeting “AI assistant · Hello!” for this session. Both the incoming text and low-risk generated draft must be simple greetings. A message must be under two minutes old. The guard checks prior attempts including manual ones, with a minute cooldown and five attempts per rolling hour. No free-form model output is automatically sent. Revert to DRAFT_ONLY for manual review. Restart without live flags to return to dry run.
6. The local worker can buffer 16 paired inbound messages during inference. No durable relay queue is provided. Disconnects, bursts, overload and shutdown can lose messages. This pilot does not detect owner replies from other devices. Use Pause or Emergency stop before taking over.
