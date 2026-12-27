# SocialPilot AI
Your conversations, your rules.

Single-owner preview. The default app and selective simulator use mock providers. Explicitly authorized local pilots can contact real providers. See [selective replies](docs/SELECTIVE.md) for the ordinary-message dashboard and activation limits.

## Try it locally

Use Python 3.12 and Node 24. Install dependencies with an internet connection. In the extracted project root on Linux or macOS run

```sh
cp -n .env.example .env
chmod 600 .env
cd backend
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m alembic upgrade head
python -m app.main
python -m uvicorn app.main:app --host 127.0.0.1 --no-access-log
```

On Windows use py -3.12 -m venv .venv and .\.venv\Scripts\Activate.ps1. Owner setup prompts privately for a password of at least 12 characters. Run setup once. On subsequent starts run migrations and Uvicorn. Keep one API process. In a second terminal from the root run

```sh
cd frontend
npm ci
npm run dev
```

Open http://127.0.0.1:5173. Sign in. Open Contacts and save demo:visitor in DRAFT_ONLY mode. Open Overview and simulate “Hi, we are hiring a Python developer”. Edit in Approvals and approve the dry run. Check Activity. Exclude that contact and repeat. Expect blocked. Emergency stop cancels pending drafts. To resume simulation uncheck stop under Rules and save. Saving rules cancels open drafts. All working hours are same-day intervals. The default zone is Asia/Kolkata.

## Components and tests

- backend/app contains FastAPI, policy, inference, provider parsers, SQLAlchemy Core async tables and the worker. backend/migrations contains Alembic revisions. Run python -m pytest -q from backend. For the browser test build frontend first, install Playwright and its Chromium binary, then run PYTHONPATH=. python tests/browser.py. CHROMIUM can specify a local browser path.
- frontend contains the responsive React control panel. Run npm test and npm run build. The overview and inbox use the latest 200 events. Counts cover this window. Activity shows the last 100 audit entries.
- mobile contains Expo Router source. From mobile run npm ci --legacy-peer-deps, npm run check and npx expo export --platform android. The app requires EXPO_PUBLIC_API_URL set to the trusted HTTPS origin without trailing slash before bundling. Use npm start for Expo development on an authorized network. A signed APK needs Android SDK, JDK 17, Gradle and a signing key. No APK is included.
- docs/openapi.json is the generated contract. Under /api/v1 use POST auth/login with a password and send the returned access token as a Bearer credential. POST auth/refresh rotates the refresh token. GET dashboard returns the owner view. POST contacts/{key} and rules expect current revisions. A 409 requires refreshing before editing. POST simulate accepts contact, event and text. POST approvals/{id} accepts action and optional reply. The updates WebSocket expects the access token as its first frame. Clients use polling or manual refresh.
- docs/SPEC.md preserves the requested scope. Consult docs/IMPLEMENTATION_TRACKER.md for actual coverage.

## Deployment rehearsal only

Compose targets native amd64 or arm64 images. Allow roughly 2 CPU cores, 4 GB RAM and 10 GB free disk as a starting estimate, unbenchmarked. Docker Compose v2 is required. Generate a unique hex POSTGRES_PASSWORD locally and store it in the private root .env. Never reuse a messaging token. Run from the root

```sh
docker compose config --quiet
docker compose up -d --build
docker compose exec api python -m app.main
docker compose ps
```

Open http://127.0.0.1:8080 locally. The dev override adds a loopback API port with docker compose -f compose.yaml -f compose.dev.yaml up -d --build. The API runs migrations before startup. Caddy serves the built SPA. PostgreSQL and Redis have no host port mappings. The worker recovers unfinished inbound events and reconciles simulated deliveries once per minute. Compose hardcodes mock inference. Stop with docker compose down. Preserve volumes. No public production command is approved. Before internet access validate image builds on the target, install trusted TLS at the edge, disable proxy access logs containing credentials, limit requests and review the gates in the tracker.

## Backup and restoration

Run sh scripts/backup.sh with the Compose database running. Encrypt the dump before copying it off host. Run sh scripts/restore.sh pilot-TIMESTAMP.bak to restore into a new pilot_restore database. It refuses an existing destination and deletes restored sessions. Check owner, event counts, schema revision and policy values on a separate isolated stack before cutover. Leave messaging off and invalidate queued work. Never replace an active database without a tested rollback and authorization. Redis is a disposable scheduler queue. For local SQLite, stop the API before copying backend/pilot.db and any sidecar files to private encrypted storage. Never commit a backup.

## Checkpoint 02

Webhook intake persists eligible events before background processing. Mock startup also recovers unfinished work. On SQLite keep the worker off and use a single API process. Use PostgreSQL for separate workers. Check Activity for uncertain delivery outcomes. Never manually retry without checking the original attempt first. Telegram connected-business requests use an offline Bot API simulator. See docs/IMPLEMENTATION_TRACKER.md for verified scope and remaining gates.

## Checkpoint 03

Read docs/IMPLEMENTATION_TRACKER.md, docs/SECURITY.md and docs/LIVE_PLAN.md. Test evidence is under docs/evidence. Setup endpoints are authenticated offline checks only.

Android signing preparation uses mobile/eas.json internal with local credentials. Resolve mobile audit findings and retest before release. On an authorized private build host install the Android SDK, JDK and compatible EAS CLI, use a private release keystore and ignored credentials.json following https://docs.expo.dev/app-signing/local-credentials/ . Set the approved EXPO_PUBLIC_API_URL before building. From mobile use eas build --platform android --profile internal --local only after build authorization. Verify the certificate fingerprint with apksigner verify --verbose --print-certs and test on an isolated device. No signing material or APK is included.

## Checkpoint 04 rehearsal and Android build

Read docs/LIVE_PLAN.md before any activation. The NVIDIA catalog now labels this endpoint deprecated. Keep mock mode. Run the connected Telegram rehearsal from backend with python -m pytest -q -k connected_demo. Open Connections to exercise the mock reply and contact scope checks. No live accounts are registered.

For Android use Node 24 and npm ci --legacy-peer-deps from mobile with the committed lockfile. Run npm audit, npm run check, npx expo install --check, then CI=1 EXPO_OFFLINE=1 npx expo export --platform android. Verify the application ID and private signing certificate against the intended release. Follow the internal local build procedure above only with authorized credentials. Use the Android SDK and JDK supported by Expo 58, record SDK and tool versions, verify the output using apksigner verify --verbose --print-certs and compare the certificate digest before installation. This workflow has not produced a signed APK.

## Checkpoint 05 · run the one-contact rehearsal

Use the README dependency installation steps. From frontend run npm ci and npm run build. From backend, activate your Python environment and run python rehearse.py. Choose a new disposable password of 12 or more characters at the hidden prompt. Use http://127.0.0.1:18945 on the same machine. The rehearsal uses an isolated temporary database, no provider credentials and a simulated connected business bot.

Open Connections, enter synthetic chat 33 and select Check Telegram scope. Open Inbox. Only one synthetic hiring message should appear, without a draft. Choose Generate mock draft, edit it, then select Approve dry run. Check Activity and press Emergency stop. Stop the terminal with Ctrl+C. Temporary application records are discarded. The test is also available via PYTHONPATH=. python tests/rehearsal_browser.py with Playwright Chromium installed.

The new default is nvidia/nemotron-3.5-lightning-30b-a3b. Existing private environment overrides take precedence. The application stays in mock mode. Follow the Windows offline credential check before requesting approval. See docs/LIVE_PLAN.md.

## Local Telegram receive-only test

Use a dedicated bot with exactly one consenting private chat selected in Secretary Mode. Confirm that selection manually. The API permission check cannot enumerate the selected chats. Stop other pollers first. [getUpdates](https://core.telegram.org/bots/api#getupdates) changes allowed update types and advancing its offset acknowledges queued events, including discarded events. Existing webhooks block startup and are left intact.

From Windows PowerShell with the existing backend virtual environment installed, prepare offline.

```powershell
Set-Location D:\Projects\SocialPilot-AI
git pull --ff-only origin main
Set-Location frontend
npm ci
npm run build
Set-Location ..\backend
.\.venv\Scripts\python.exe receive.py
```

Only after explicit approval for one live session run `.\.venv\Scripts\python.exe receive.py --live` and type `APPROVE RECEIVE ONLY`. Enter independently verified numeric Telegram owner and tester user IDs, a new temporary password (12–128 characters) and the dedicated bot token privately. Never paste them into chat. If IDs are unknown, pause.

Sign in at http://127.0.0.1:18946 with that password. Login begins the checks and up to 40 polls within five minutes. Once Ready appears, privately share the displayed one-time phrase with the tester to send exactly once to the owner's personal account. If the connection event is missing, verification waits for the matching message. The receiver checks the current connection before display. Expect one test card. Edits and deletions remove content. Emergency stop or sign out clears the card and stops polling. Close with Ctrl+C even if you close the tab. Do not restart without renewed approval.

This isolated SocialPilot dashboard uses session memory only, with no access to ordinary application history, AI or outbound endpoints. No public listener or webhook is needed.

## Controlled Telegram draft and optional manual reply

Stop the previous process with Ctrl+C. Keep the same backend directory and database. Confirm the single selected tester consents to the question being processed by NVIDIA. Revoke keys ever shared in chat and use a fresh dedicated key. Use only a trusted local terminal, never command-line arguments or chat for secrets.

```powershell
Set-Location D:\Projects\SocialPilot-AI
git pull --ff-only origin main
Set-Location frontend
npm ci
npm run build
Set-Location ..\backend
$env:LLM_PROVIDER="mock"
$env:AUTOMATION_ENABLED="false"
$env:DRY_RUN="true"
$env:NVIDIA_MODEL="nvidia/nemotron-3.5-lightning-30b-a3b"
$env:NVIDIA_DAILY_REQUEST_LIMIT="200"
$env:NVIDIA_MAX_OUTPUT_TOKENS="256"
.\.venv\Scripts\python.exe receive.py
```

After approval for another polling session choose **one** launch mode from backend.

- Draft only with no send capability — `.\.venv\Scripts\python.exe receive.py --live --draft`
- For a planned end-to-end demo with a separate final send decision — `.\.venv\Scripts\python.exe receive.py --live --draft --allow-one-reply`

Type `APPROVE TEST POLLING`. Enter the numeric owner and tester IDs, new temporary dashboard password and bot token privately. The second mode also requires `ENABLE MANUAL SEND` to unlock review. Enter a fresh NVIDIA key at the hidden prompt. No provider requests until login.

1. Sign in at http://127.0.0.1:18946. The same five-minute / 40-poll limit and webhook restrictions apply. Once Ready, privately give the tester the entire displayed question and session code to send once to the owner's account.
2. Review the received card. Only after explicit inference approval choose **Generate AI Reply** and confirm one Lightning request. Only the fixed vacancy question goes to NVIDIA alongside system instructions and schema. Check intent, reply, latency and usage.
3. Edit locally or reject. In the second mode **Review for sending** freezes the edited text for inspection. Back to edit invalidates that confirmation. Only after separate authorization for the exact reply choose **Approve and send one real reply**. Telegram acceptance does not prove receipt. Confirm privately with the tester. On uncertainty inspect Telegram manually and never retry.
4. Emergency stop, close with Ctrl+C and disconnect the test bot when finished. Drafts expire in memory. Draft-only sessions cannot be upgraded. Starting over requires fresh approval, message and quota. Do not reset the database.

## Conversation playground

Stop any existing pilot separately. The playground runs on its own loopback port and cannot stop other processes. Build frontend with npm run build, then from the existing Windows backend directory use one command.

- Offline template preview — `.\.venv\Scripts\python.exe playground.py`
- NVIDIA preview — `.\.venv\Scripts\python.exe playground.py --nim`

Open http://127.0.0.1:18949 and sign in with the temporary password you entered in the terminal. NVIDIA mode requires a fresh dedicated key at the hidden terminal prompt. Keep the global provider mock, automation off and dry-run on. No Telegram token is required. Do not enter credentials or real private conversations as test text.

Choose a reply language or match the message. Try a synthetic check-in with optional style instructions. Context starts empty. Use last exchange as context copies a shortened pair into the editable context box. Review the exact user fields before confirming one request within 90 seconds. The model also receives the application system prompt and JSON schema. Each live approval permits one attempt on the reviewed model, no automatic retry, with a 256 output-token cap. Blocked or invalid responses can still consume an attempt. The shared daily counter resets at midnight UTC. Only validated outputs contribute to displayed token totals.

Use End session then Ctrl+C. Requests in flight cannot be recalled. The runner keeps the key and pending text in process memory. Only aggregate live usage goes to the backend database. No send or polling endpoints are mounted. No conversation history is loaded from Telegram. Mock responses are templates and cannot demonstrate live model quality.

### Comparing models in NVIDIA mode

Lightning remains the default. For a comparison, leave optional facts blank, approve one sample, then switch **Model for this request** to `qwen/qwen3-next-80b-a3b-instruct` without editing other fields. Review and approve again. Both drafts and their usage appear together. Editing the input clears the comparison. The second request shares the same quota and cooldown. Availability and output format depend on the endpoint. There is no automatic fallback.

Try short transliterated messages, compound questions and an English control. Compare whether the response answers each part, keeps the language and script, and avoids invented commitments. One pair costs two attempts. Use only synthetic messages. The model choice does not affect Telegram.

### Multilingual reply review

Select match for automatic routing or explicitly choose Telugu (తెలుగు), Hindi (हिन्दी), Romanized Telugu (Latin letters), Hinglish (Latin letters) or English. Review shows the language preference. In NVIDIA mode the model infers the topic and, with match selected, the language from the complete message. Language selection takes priority over style. Use style for tone, for example “Friendly and concise. Keep the same level of formality.” Optional context is limited to the text you review.

In NVIDIA mode, **Optional facts for this reply** can stay empty for any message. The model may invent everyday details for a fictional sample. Supply details to constrain the draft and verify them yourself. For example, for a meal question, supply “I just finished lunch.” Review the facts before approving. This field clears after a confirmed request returns. Optional context is separate. Clear it if you do not want to include it again.

The playground displays original validated model drafts, without replacing them with templates. A review warning can accompany a possible claim, unsupported language, repeated question or commitment. Flagged drafts cannot be copied into context with the reuse button. Invalid, unsafe or malformed output can still be withheld. No automatic retry or Telegram delivery occurs. The offline simulator uses labeled templates. Telegram keeps independent delivery checks and requires manual review for personal topics. Language and safety heuristics can miss mistakes.
