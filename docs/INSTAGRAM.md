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
