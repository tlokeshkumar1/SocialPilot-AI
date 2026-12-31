# Selective Telegram replies

The existing receive.py demonstration remains available. The selective runner reuses its local dashboard, Telegram transport, Lightning client and daily quota. It has its own encrypted policy store. It starts stopped and denies every unlisted contact. No existing demo settings are imported.

## Windows simulation

Stop previous receivers. From an existing checkout with the backend virtual environment installed, use PowerShell.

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
.\.venv\Scripts\python.exe selective.py
```

Create a strong unique profile passphrase (16+ characters) and a different temporary dashboard password (12+). Open http://127.0.0.1:18946. No bot token or NVIDIA key is needed.

1. Keep synthetic contact 22. Choose Auto reply, save and start simulation. Try “Could we talk about a Python job?” and check the disclosed simulated reply.
2. Change the simulator ID to 44 without creating a rule. Send another synthetic question. The attempt counter must stay unchanged.
3. Return to 22 and simulate an owner reply. The rule changes to Paused. Resume only through an explicit rule change. Stop and restart the program to check saved settings.
4. Draft only never dispatches. Manual approval allows editing and one confirmation. Auto reply holds advertising, unknown intent, low confidence or model-requested review. Discard a held suggestion or reply personally. Disabled, excluded and paused contacts cannot trigger inference. Rule changes discard pending work and memory. Timers and message high-water marks survive changes.
5. Select working hours in India time, including overnight ranges. Equal hours close the window. Memory defaults to zero and stores up to three successful exchanges normally truncated to 90 characters per side. Templates simulate language and classification. Actual style adherence needs model validation.

## One-contact rehearsal

From backend, run `python -m pytest -q tests/test_selective.py -k during_takeover`. This uses temporary profiles and mock transports. It exercises the pilot's three-second delay, including stop, loss of reply rights, owner takeover, exclusion and expiry. The uninterrupted case must send exactly one AI-labeled mock reply.

For an explicitly approved live run, use a consenting tester and a synthetic question such as “Could we discuss a Python developer vacancy?” Keep memory at zero. The tester should wait until polling starts. The model may require review, even for this question. Do not force delivery or retry a held draft. Personal check-ins and casual messages are held by default. The optional greeting exception is described below. The playground's fictional samples are never used here.

Record only the outcome, attempt counts, disclosure and tester confirmation. Stop and disconnect after the run. Do not record IDs, tokens or private messages in the tracker.

## When Hello is held

A held draft uses the pilot's single inference. The daily NVIDIA counter is separate. A later message cannot get a second draft, and changing modes cannot release the held one. Check Telegram directly if a send is uncertain. Stop, close the process and obtain separate approval before another run.

For a newly approved run, configure the pinned tester while stopped. Choose Auto reply, enable **Allow simple greetings in Auto reply** and save. The exception defaults off. In the one-attempt pilot, both the input and generated text must be greetings alone. For example, an offer of help appended to a greeting still needs review. The model must classify the draft as casual and low risk without requesting approval. The original permission, timing, disclosure and takeover checks still apply. If a full draft needs manual approval, select Manual approval before starting a separate run.

## Limited live gate

No public deployment. No live authorization is implied. Only after approval for one bounded test, use the existing backend directory and run `.\.venv\Scripts\python.exe selective.py --pilot`. This is an explicit real-provider exception to the ordinary mock defaults. Do not run any other poller. Check the dedicated bot, Secretary Mode and its single selected chat manually. Telegram polling advances queued updates and sets allowed update types. Existing webhooks block startup.

The first run pins the owner and one consenting tester using hidden numeric IDs and saves the dedicated bot and fresh NVIDIA credentials in the encrypted pilot profile. Enter secrets only at local prompts. Confirm which data NVIDIA may receive, including the incoming text, instructions and any enabled memory. Use a non-sensitive test question and memory zero. Choose Auto reply only for that approved chat. Save and explicitly start the pilot. Wait for polling before asking the tester to send one ordinary question. The first eligible message can consume the entire authorization.

The pilot ends after five minutes or 40 polls, with at most one Lightning attempt and one Telegram send attempt. The model is fixed to Lightning, with 256 output tokens. A three-second delay lets observed owner replies cancel pending automatic sends. Telegram acceptance does not prove receipt. Confirm with the tester. Review any uncertain outcome directly in Telegram and clear the lock only after checking. Never retry automatically.

Press Emergency stop, verify Stopped and close with Ctrl+C. Disconnect the bot. Before changing the one-contact limit, separately authorize and document both a live stop test and a live rights-revocation test on the same chat. Use draft-only mode, revoke reply rights during polling and check that access stops before any further inference or delivery. Test stop with no pending send first. No new tester or unattended live operation until both checks pass.

## Reproducing local checks

Run `python -m pytest -q` and `ruff check .` from backend. With the frontend built and Playwright Chromium installed, set PYTHONPATH to the backend directory and run tests/browser.py, tests/rehearsal_browser.py, tests/polling_browser.py and tests/selective_browser.py. Use npm test and npm run build from frontend. Android checks use npm run check and offline Expo export from mobile.

## Read-only emergency stop and revocation checks

Stop all receivers first. Update the checkout and rebuild the frontend. From backend run `.\.venv\Scripts\python.exe selective.py --safety-check` with the existing encrypted live pilot profile. The check pins the stored connection and owner. It refuses unresolved sends. Enter the displayed approval only for an authorized run. Sign-in starts a five-minute monitor. Its only Telegram calls are getMe, getWebhookInfo and getBusinessConnection. No updates are consumed and no model or send routes are enabled.

1. In the first run wait for Reply permission verified. Click Emergency stop. Verify Stopped and an unchanged check count after ten seconds. Close with Ctrl+C.
2. In a separately approved run wait for a successful check. Remove reply permission for the same bot in Telegram. The monitor must stop. Record explicit confirmation only if Telegram reports disabled access or a false reply right on the same owner and connection. Missing rights, API errors or mismatched identities halt the check but leave revocation unverified. Keep access disabled and close the process.

These checks exercise the dashboard stop and permission path without an in-flight send. They do not demonstrate cancellation of an already submitted request. Keep the one-contact and one-attempt limits until evidence is reviewed.

## Continuous mode for one pinned tester

This is a separate opt-in live runner. Keep the same consenting tester. First verify stop and revocation using the read-only checks above, then restore the same connection and limited reply rights. If Telegram replaced the connection ID, stop and reverify the profile. Do not bypass the identity check. The CLI asks you to confirm readiness locally. It cannot verify past tests.

After rebuilding the frontend, from backend run `.\.venv\Scripts\python.exe selective.py --continuous`. The existing pilot profile is required. Unlock it locally and use a new dashboard password. Open http://127.0.0.1:18946 and review the saved rule before selecting Start continuous replies. Polling acknowledges updates. Eligible text, instructions and enabled memory are shared with NVIDIA. Each accepted auto reply is labeled. Stop other receivers before use.

There is no five-minute or one-attempt cap in this mode. The default rule allows three replies per hour with a 60-second cooldown. Hourly limits still skip messages. During cooldown, continuous Auto reply retains just the latest eligible message in memory if it can be rechecked before the five-minute expiry. Newer messages replace it. Stopping, editing, deleting or owner takeover cancels pending work. No send is retried. Start with memory zero. Use two synthetic recruitment questions separated by more than the cooldown. A review hold is valid. Casual conversation requires review unless the separate casual reply option is enabled. Personal takeover pauses the rule. Permission errors and uncertain delivery stop the session. Never retry an uncertain send. Emergency stop then Ctrl+C ends the runner. Restart explicitly to resume. No automatic background startup or network retry.


### Continuous greeting delivery

With simple greetings enabled in Auto reply, a fresh plain greeting can receive just the greeting portion of a validated casual draft. If a complete greeting ends in a period or exclamation mark and a single follow-up question follows, the runner drops that question and validates the greeting again. The dashboard, Telegram request and optional memory use the same AI-labeled text. Drafts requesting approval, personal questions and ambiguous responses remain held. No earlier held messages are replayed.


### Low-risk casual replies

In continuous mode, while stopped, choose Auto reply and enable **Allow low-risk casual replies** for the pinned tester. Save before starting. This separate permission defaults off. The greeting checkbox still controls plain greetings. Old held drafts stay withheld.

A casual draft needs low model risk, confidence of at least 0.8 and no model approval request. Recognized location, family, meal, invitation and activity topics remain held. The filters also hold detected commitments and some sensitive terms. These are heuristics. A model can misread a message or invent a personal detail. Use manual approval when that would matter. Stop polling and restart the process before enabling a different mode.

### Assistant identity and public facts

With the live runner stopped, edit **Assistant identity for this contact**. Save the rule before starting. J.A.R.V.I.S is the editable default name. The owner display name, public facts and GitHub handle start empty. Enter only facts approved for this contact, including short descriptions of your projects. Leave GitHub blank to withhold the profile link. Use a username without a URL. Saving changes clears old exchanges.

The encrypted contact rule is local. Eligible model requests include the selected profile, so NVIDIA and the recipient may see those details. Do not paste credentials, private records or confidential project information. There is no GitHub lookup or automatic import from other chats. For direct English profile requests such as “share your GitHub profile”, the server constructs the URL from the saved handle even if the model omits the link marker. Other explicit GitHub requests still require the marker. Existing review checks apply. Arbitrary model-generated URLs remain blocked.

Remembered turns controls how many recent accepted exchanges are available (zero to three). Each side is normally limited to 90 characters. A grouped sender turn keeps the last 180 characters. With memory enabled, up to three recent unanswered fragments (100 characters each, bounded by the selected depth) can accompany the latest message to NVIDIA as separate context, including the sender text of a held request. Unsent AI drafts are excluded. Set memory to zero to disable both forms of context. Older exchanges are dropped first to fit the request. Skipped and withheld messages are not delivered exchanges. The assistant can still misunderstand context. Test new facts in Draft only before enabling automatic replies. Identity and duplicate checks are heuristic.

### Optional Pinecone portfolio

Continuous mode alone can search a document index using integrated embedding on chunk_text. Use a dedicated index and namespace public-v1. Set PINECONE_HOST to the index host and PINECONE_API_KEY through the process environment. Set SOCIALPILOT_KB_SENDER to the numeric pinned tester ID and SOCIALPILOT_KB_FILE to the absolute path of your approved JSON file. The example portfolio uses public project descriptions. Keep private edits outside Git.

To update, run python -m app.knowledge from backend with write access. Use read-only access at runtime when possible. Removing an entry locally excludes it from future retrieval but leaves the remote document in place. Clear old history when changing permissions.

Only recognized topics and owner-related keywords are searched. Pinecone receives topic labels, never the full chat or tester ID. Only matching, locally approved text is eligible for NVIDIA. Missing settings, timeouts, low relevance and oversize context fall back to the regular profile. Routing uses keywords and recent context and can miss paraphrases.

The continuous dashboard displays the saved profile. If sharing is off, stop polling and save a username without a URL. A fresh direct request is required. Repeated link markers on a direct request resolve to a single approved URL.

### Personal secretary for the pinned tester

Stop polling. In Assistant identity, enable Personal secretary, enter the owner display name and choose a relationship for tone. Set Remembered turns to 3, save and verify the status before starting. Start with Draft only to check the model. Auto reply with casual replies enabled allows a limited set of low-risk, model-generated logistics questions and acknowledgments. Personal secretary is off by default.

The inbox groups likely invitation details for up to 15 minutes between updates. It keeps at most 15 requests in the encrypted local profile. Each request retains the most recent sender lines up to the configured memory depth. These messages may be shared with NVIDIA for drafting. Routing uses language patterns and may miss or misgroup a message. Check the original conversation before deciding. The dashboard shows raw sender text and a ten-minute reminder when due. There is no background push service or calendar lookup. Disabling secretary mode, disabling or excluding the contact, changing owner name, and inbound edits or deletions clear the contact inbox. Dismiss removes an individual request.

Only the current eligible request can receive a new owner-authored decision. Accept, Decline and Suggest another time prepare editable text. Review and send requires a separate confirmation. The normal five-minute message age limit, cooldown, hourly limit, permission refresh, pause, takeover and uncertain-delivery rules apply. Older entries are read-only apart from reminder and dismissal. Respond directly in Telegram if the decision window has closed. A reminder does not extend that window. Never resend an uncertain decision.

### Owner identity and movie plans

Confirm the saved owner and assistant names at the top of the continuous dashboard. Identity and direct English questions about attending an outing can use the configured profile with the secretary switch off. The switch controls inbox capture. Turn it on before a new invitation if you want the dashboard to collect the details. A correction referring to the owner and a subsequent attendance question can update the same invitation. A request for a movie recommendation alone does not create an invitation.

For recognized English casual drafts, profile-aware checks keep appropriate wording and can substitute a short identity, logistics question or unconfirmed attendance statement. They never infer acceptance from an incoming message. Risk, approval, cooldown, hourly and duplicate checks still apply.

When the owner name is blank, the assistant identifies itself by its configured name and role without guessing the owner. Stop polling and use Go to assistant identity to configure the name and secretary switch. Saving a display name makes it available to the model and this contact. For recognized English check-ins, a short social reply may pass without a generic support question. The assistant should acknowledge a delayed reply without guessing a cause. A movie logistics question does not authorize attendance.

### Follow-ups after an owner decision

After a confirmed inbox send, the running session can link a related invitation follow-up for 15 minutes from the last sender message. This uses the latest invitation details and up to 90 characters of the previous owner reply. The temporary link clears on stop, rule changes, takeover, edits and deletions. A linked request displays the previous reply and requires a fresh written decision. The dashboard labels accepted inbox decisions. Movie and time choices that match the decision rules go straight to review without model inference. Cooldown and rate limits still apply. An owner reply about one detail never grants permission to choose the next one.
