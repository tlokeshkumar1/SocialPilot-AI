```markdown

# SOCIALPILOT AI — COMPLETE PROJECT EXECUTION PROMPT

## 1. PROJECT IDENTITY

Project Name: SocialPilot AI
Motto: Your conversations, your rules.

Build a production-oriented, privacy-first, self-hosted
AI messaging automation platform powered by NVIDIA NIM.

The platform should selectively automate conversations
across Telegram, Instagram and WhatsApp, subject to
official platform capabilities and policies.

The application must NOT automatically reply to everyone.

Users retain full control over their conversations,
contact permissions and AI-generated messages.

## 2. YOUR ROLE

Act as a:

- Senior software architect
- Python backend engineer
- Full-stack developer
- Android application developer
- AI/LLM engineer
- Database engineer
- DevSecOps engineer
- Security engineer
- QA and automation testing engineer

Work directly in the connected remote development server.

Do not stop after providing documentation, architecture,
recommendations or example code.

Implement actual application files, execute tests,
resolve failures and establish verified checkpoints.

## 3. PROJECT RECOVERY AND ENVIRONMENT DISCOVERY

Before starting implementation:

1. Inspect the current workspace.
2. Locate any existing SocialPilot AI implementation.
3. Inspect accessible project folders and repositories.
4. Check whether a SocialPilot AI source ZIP exists.
5. Read existing project specifications and documentation.
6. Read applicable AGENTS.md files.
7. Identify the latest verified implementation checkpoint.
8. Inspect git status without modifying unrelated files.

If the existing source code is available:

- Audit its current implementation.
- Preserve working functionality.
- Continue from its latest verified checkpoint.
- Do not rebuild unnecessarily.

If the original source code is unavailable:

- Explicitly document that recovery was unsuccessful.
- Start a fresh implementation using the specifications
  in this master prompt.
- Do not repeatedly ask me for missing source files.
- Do not fabricate previous implementation progress.

Inspect:

- Operating system
- CPU architecture
- CPU cores
- Available RAM
- Available disk space
- Python version
- Node.js version
- Docker availability
- Docker Compose availability
- Git availability
- Existing services
- Available application ports

Support both linux/amd64 and linux/arm64 environments.

The intended production target is an Ubuntu remote
server, potentially Oracle Cloud ARM64 Always Free.

The development environment and deployment environment
may have different CPU architectures.

Do not assume the current server is the Oracle server.

## 4. PRIMARY USE CASES

Implement the following messaging automation scenarios:

### Personal contacts

- Never automatically reply to excluded contacts.
- Never process excluded contacts using NVIDIA NIM.
- Allow family and friends to remain completely private.

### Selected contacts

- Enable automation individually.
- Set contact-specific AI personalities.
- Configure permitted topics and reply behavior.
- Allow manual takeover.

### Unknown contacts

- Optionally ask who they are.
- Politely ask why they are contacting the account owner.
- Classify the conversation purpose.
- Notify the owner when necessary.

### Advertisements

- Identify promotional messages.
- Ignore unwanted advertisements.
- Generate polite rejection messages where enabled.
- Handle inbound advertisement enquiries.

### Recruiters

- Identify recruitment-related conversations.
- Ask for job descriptions.
- Ask for company information.
- Ask for salary range and location.
- Ask for interview details.
- Notify the owner of relevant opportunities.

Never accept job offers or make commitments automatically.

### Business enquiries

- Collect initial customer requirements.
- Ask relevant follow-up questions.
- Share only approved information.
- Summarize the enquiry for the owner.

### Suspicious conversations

- Identify potentially suspicious messages.
- Flag phishing attempts and suspicious requests.
- Do not automatically open links.
- Do not share passwords, credentials or OTPs.

### Smart follow-ups

- Identify important unanswered conversations.
- Notify the owner.
- Prepare follow-up drafts.
- Send only when explicitly permitted.

## 5. TECHNOLOGY STACK

### Backend

- Python 3.12+
- FastAPI
- Pydantic v2
- SQLAlchemy 2.0 async
- Alembic
- HTTPX
- REST API
- WebSockets

### Web frontend

- React
- Vite
- TypeScript
- Tailwind CSS
- shadcn/ui
- TanStack Query
- React Router
- Lucide icons

### Mobile application

- React Native
- Expo
- Expo Router
- Expo SecureStore
- Android-first development

### Database

- PostgreSQL

### Background processing

- Redis
- Dramatiq

### AI inference

- NVIDIA NIM hosted LLM API
- OpenAI-compatible API client or HTTPX
- Structured response generation
- Pydantic validation

### Authentication

- Argon2id password hashing
- JWT access tokens
- Secure refresh token rotation
- Session revocation

### Infrastructure

- Docker
- Docker Compose
- Caddy reverse proxy
- HTTPS
- GitHub Actions

### Testing

- Pytest
- Pytest-asyncio
- Vitest
- React Testing Library
- Playwright
- Mock messaging providers
- Mock NVIDIA NIM inference provider

### Engineering principles

- Modular monolith for the MVP
- Clean architecture
- Separation of concerns
- Dependency injection
- Strong typing
- Deterministic authorization
- Secure default configuration
- Provider-independent interfaces

Do not introduce Kubernetes, unnecessary microservices,
vector databases, LangChain or LangGraph unless a
demonstrated requirement justifies them.

## 6. NVIDIA NIM CONFIGURATION

Use openai/gpt-oss-20b as the default LLM.

Configuration:

NVIDIA_BASE_URL=https://integrate.api.nvidia.com/v1
NVIDIA_API_KEY=
NVIDIA_MODEL=openai/gpt-oss-20b
NVIDIA_TIMEOUT_SECONDS=30
NVIDIA_DAILY_REQUEST_LIMIT=200
NVIDIA_MAX_OUTPUT_TOKENS=256
NVIDIA_TEMPERATURE=0.3

LLM_PROVIDER=mock
AUTOMATION_ENABLED=false
DRY_RUN=true

Treat generation parameters as configurable and verify
their compatibility with the selected NVIDIA model.

The application must not require a dedicated GPU.

All actual AI inference occurs through the configured
NVIDIA NIM service when live inference is enabled.

Implement:

- Asynchronous inference client
- Configurable model selection
- Configurable provider base URL
- Connection and request timeouts
- Exponential backoff
- Rate-limit handling
- HTTP error handling
- Circuit breaker
- Token usage tracking
- Configurable input limits
- Output validation
- Context truncation
- Mock inference mode
- Safe fallback behavior

The 200-request daily limit is an application-level
restriction, not an assumed NVIDIA provider limit.

Enforce the limit atomically across concurrent workers.

Count live inference attempts against the budget
according to a documented policy.

Do not send real inference requests until explicitly
approved by me.

Never expose NVIDIA_API_KEY in:

- Frontend code
- Mobile application
- API responses
- Application logs
- Git history
- Test fixtures
- Downloadable archives

## 7. AI RESPONSE ENGINE

Implement the following capabilities:

- Intent classification
- Conversation summarization
- Language detection
- Natural response generation
- Spam classification
- Advertising message classification
- Recruitment message classification
- Business enquiry classification
- Risk classification
- Conversation context analysis
- Suggested action generation

Support:

- English
- Telugu
- Hindi
- Hinglish
- Romanized Telugu
- Mixed-language conversations

Use configurable reply personalities:

- Professional
- Friendly
- Casual
- Formal
- Concise
- Custom

Allow the account owner to configure individual prompts
for eligible contacts.

Support low-cost deterministic processing before using
the LLM wherever possible.

Avoid unnecessary inference calls.

The AI engine must return structured output.

Example:

{
  "intent": "recruitment",
  "language": "english",
  "risk_level": "low",
  "confidence": 0.92,
  "suggested_action": "draft",
  "reply": "Thanks for contacting me. Could you share the job details?",
  "requires_approval": true
}

Validate all fields using Pydantic.

Treat model confidence as an uncalibrated heuristic,
not as authorization or proof of accuracy.

Never permit the LLM to directly:

- Send messages
- Modify automation rules
- Change contact permissions
- Reveal credentials
- Execute arbitrary code
- Approve financial transactions
- Access unrelated conversations
- Access private user data without authorization

The deterministic policy engine must always make the
final authorization and delivery decision.

## 8. CONTACT PERMISSION ENGINE

This is the most important component of SocialPilot AI.

Implement the following automation modes:

- DISABLED
- DRAFT_ONLY
- AUTO_REPLY
- CUSTOM_RULE
- PAUSED

Contact policies:

- Explicit allowlist
- Explicit exclusion list
- Individual contact settings
- Conversation-specific settings
- Platform-specific settings
- Optional eligible unknown-contact rules
- Category-based automation
- Working hours
- Vacation mode
- Weekend mode
- Temporary pause
- Permanent exclusion
- Manual takeover

Default automation policy:

DISABLED

Rule precedence:

1. Global emergency stop
2. Tenant authorization
3. Platform capability and permission restrictions
4. Explicit contact exclusion
5. Conversation exclusion
6. Manual takeover
7. Contact-specific rules
8. Conversation-specific rules
9. Category-specific rules
10. Global default policy

Exclusion rules always take precedence over enable rules.

Unknown-contact automation must be explicitly enabled.

Never assume a messaging provider exposes the account
owner's complete address book.

Use only verified provider metadata.

An excluded contact must result in:

- Zero LLM inference requests
- Zero automated outbound replies
- No unnecessary storage of private message content

Recheck permissions immediately before outbound delivery.

If a user disables automation while a reply is queued,
invalidate the queued reply.

## 9. PLATFORM INTEGRATION ARCHITECTURE

Create a common MessagingProvider interface.

Supported provider operations should include:

- Validate connection
- Verify webhook authenticity
- Normalize incoming message
- Validate conversation permissions
- Send eligible reply
- Process message delivery updates
- Refresh credentials where supported
- Check connection health
- Disconnect platform
- Report capabilities

Use official provider APIs only.

Verify current official provider documentation before
implementing each integration.

Do not bypass platform restrictions.

Do not use unofficial WhatsApp session automation,
unauthorized browser scraping, account impersonation,
notification interception or bulk unsolicited messaging.

### TELEGRAM — PRIORITY 1

Implement the official Telegram Bot API.

Investigate and implement supported connected business
bot / Secretary Mode functionality.

Support:

- Bot token validation
- Business connection events
- Business connection identifiers
- Incoming eligible messages
- Selected chat permissions
- New-chat and non-contact policies where supported
- Excluded users
- Reply permissions
- Webhook secret verification
- Connection status
- Manual conversation pause
- Connection revocation
- Message delivery

Clearly distinguish:

- Standard Telegram bot conversations
- Connected business bot conversations

Do not claim that a normal Telegram bot can read arbitrary
personal account messages.

### INSTAGRAM — PRIORITY 2

Use the official Instagram Messaging API.

Support eligible professional Instagram accounts.

Implement:

- Official authentication flow
- Required permission verification
- Access token management
- Webhook verification
- Incoming direct messages
- Eligible conversation replies
- Messaging window enforcement
- Account disconnection
- Integration health
- Token expiration handling

Document any app review or account eligibility requirements.

Do not claim support for regular personal accounts
unless officially supported.

### WHATSAPP — PRIORITY 3

Investigate the current official WhatsApp Business
Solution Terms and India-specific platform eligibility.

Implement only officially permitted business messaging
use cases.

Support, where permitted:

- WhatsApp Business Cloud API
- Business number identifiers
- Webhook verification
- Incoming business messages
- Eligible customer service replies
- Approved message templates where necessary
- Messaging window enforcement
- Delivery status
- Connection health

Do not provide a general-purpose AI assistant over
WhatsApp if prohibited by the applicable terms.

If the intended integration is restricted:

- Keep WhatsApp disabled.
- Document the specific limitations.
- Expose an accurate capability status in the dashboard.
- Do not implement unofficial workarounds.

## 10. MESSAGE PROCESSING PIPELINE

Implement this sequence:

Incoming message
-> Verify provider event authenticity
-> Normalize event
-> Identify tenant and connection
-> Deduplicate event
-> Verify connection status
-> Evaluate contact permission
-> Check emergency stop
-> Check manual takeover
-> Check messaging provider restrictions
-> Check conversation and usage limits
-> Perform deterministic classification
-> Call NVIDIA NIM only when authorized
-> Validate structured AI output
-> Apply final reply policy
-> Ignore, flag, draft or enqueue reply
-> Recheck permissions before delivery
-> Send through official provider API
-> Store minimal delivery outcome
-> Update activity and audit records

Implement protection against:

- Duplicate webhook delivery
- Duplicate outbound messages
- Bot-to-bot reply loops
- Unauthorized account access
- Cross-tenant information leakage
- Stale queued messages
- Out-of-order processing
- Concurrent rule changes
- Sending after disconnection
- Sending after manual takeover
- Sending after emergency stop
- Malformed provider events
- Prompt injection

Use a transactional outbox or an equivalent reliable
outbound delivery mechanism.

Do not blindly retry ambiguous message delivery failures.

## 11. HUMAN APPROVAL SYSTEM

Implement a reply approval queue.

Each draft must show:

- Messaging platform
- Eligible conversation
- Incoming message
- AI-generated reply
- Intent category
- Risk category
- Creation time
- Current policy status

Allow:

- Approve
- Edit and approve
- Reject
- Ignore
- Pause contact automation
- Permanently exclude contact

Sensitive topics must require approval.

Examples:

- Payments
- Banking
- Financial information
- Legal commitments
- Passwords
- Account verification
- OTPs
- Personal information
- Medical emergencies
- Job offer acceptance
- Contractual agreements

Approving a draft must not override a current contact
exclusion or provider permission restriction.

Require explicit live activation before any approval can
result in real message delivery.

## 12. WEB DASHBOARD

Build a complete, polished and responsive web application.

Design:

- Modern original SaaS-style interface
- Light and dark themes
- Responsive sidebar
- Accessible components
- Consistent typography
- Clean spacing
- Meaningful status indicators
- Functional navigation

Do not replicate a proprietary messaging dashboard
pixel-for-pixel.

Required pages:

1. Login
2. Account setup
3. Overview dashboard
4. Unified inbox
5. Conversations
6. Contacts
7. Automation rules
8. Contact-specific settings
9. Platform connections
10. AI model configuration
11. AI personality configuration
12. Approval queue
13. Message history
14. Usage analytics
15. Activity logs
16. Notifications
17. Privacy and security
18. General settings
19. Integration health
20. Backup and data management

Dashboard metrics:

- Connected accounts
- Eligible conversations
- Excluded conversations
- Incoming eligible messages
- Automated replies
- AI-generated drafts
- Pending approvals
- Ignored messages
- Flagged messages
- NVIDIA NIM usage
- Estimated AI usage
- Provider errors
- Integration health

Include a prominent emergency stop control.

Build real API integrations.

Do not display fabricated statistics or non-functional
decorative buttons.

Clearly label any synthetic demonstration data.

## 13. CONTACT MANAGEMENT UI

Allow users to configure:

- Contact display name
- Platform
- Provider conversation identifier
- Automation mode
- Custom instructions
- Response language
- Preferred personality
- Working-hour restrictions
- Maximum replies per period
- Memory configuration
- Approval requirements
- Contact exclusion

For providers that do not expose an address book,
manage contacts based on officially accessible
conversation identifiers.

Provide searchable contact and conversation lists.

Support category filters and clear permission indicators.

## 14. MOBILE APPLICATION

Build an Android-first React Native Expo application.

The mobile application must act as a control client
for the remote FastAPI backend.

Features:

- Secure login
- Dashboard
- Unified inbox
- Contact selection
- Automation settings
- Pending reply approvals
- Edit and approve replies
- Manual takeover
- Connection management
- AI settings
- Usage statistics
- Notifications
- Emergency stop

Store credentials securely using Expo SecureStore.

Never embed NVIDIA API keys or messaging provider
credentials in the Android application.

Do not rely on continuous Android background execution
for core automation.

The remote server must handle automation continuously
whenever it is operational.

If native build tooling is unavailable, provide a
working responsive web/PWA alternative and document
the remaining APK build requirements.

Do not claim that an APK exists unless actually built.

## 15. DATABASE DESIGN

Implement normalized PostgreSQL models for:

- Users
- User sessions
- User preferences
- Platform connections
- Encrypted credentials
- Platform capabilities
- Contacts
- Contact permissions
- Conversations
- Messages
- Automation rules
- AI personalities
- Conversation memory
- AI requests
- Daily usage budgets
- Reply drafts
- Approval decisions
- Webhook events
- Outbound messages
- Outbox jobs
- Message delivery records
- Notification preferences
- Audit events

Implement:

- Primary keys
- Foreign keys
- Unique constraints
- Appropriate indexes
- Tenant ownership
- UTC timestamps
- Configurable retention
- Data deletion
- Migration validation

Use Alembic database migrations.

Ensure all queries are tenant-scoped.

Do not store unnecessary excluded conversation content.

## 16. CONVERSATION MEMORY

Implement bounded conversation memory.

Memory must be:

- Disabled or limited by default
- Enabled only for eligible conversations
- Configurable per contact
- Tenant isolated
- Retention controlled
- Deletable by the owner

Do not use all private messages as global AI context.

Use only relevant and authorized conversation history.

Support optional user-approved conversation summaries.

Avoid sending complete histories to NVIDIA NIM
when a smaller context is sufficient.

## 17. AUTHENTICATION AND SECURITY

Implement:

- Secure password hashing
- JWT access tokens
- Refresh-token rotation
- Logout
- Session revocation
- Authorization middleware
- Tenant isolation
- Encryption of provider credentials
- Secret redaction
- Strict CORS configuration
- Request size limits
- Endpoint rate limits
- Webhook verification
- Input validation
- Secure database access
- Audit logging
- Configurable data retention
- User-controlled deletion

Do not require multi-user public registration for the
first personal deployment.

Support a secure initial owner-account setup.

Never create a production default password.

Do not expose PostgreSQL or Redis publicly.

Never log full sensitive message contents by default.

Treat all incoming messages and model-generated
content as untrusted input.

Protect against prompt injection and unauthorized actions.

Clearly disclose automated AI-generated replies and
third-party inference processing where applicable.

## 18. USAGE CONTROL AND COST OPTIMIZATION

The target is a low-cost personal deployment.

Aim to operate on existing free resources where
available and compatible with their terms.

Implement:

- Daily AI request budget
- Per-contact reply limits
- Per-conversation rate limits
- Global reply limits
- Context size limits
- Output token limits
- Request timeout
- Duplicate event suppression
- Deterministic filtering
- AI usage monitoring
- Provider usage status
- Budget exhaustion handling

Use zero LLM calls for excluded contacts.

Avoid LLM calls for messages that deterministic rules
can safely ignore.

Where suitable, classify and generate a suggested reply
in a single inference call.

Do not claim NVIDIA NIM or external messaging APIs
are permanently free.

Do not activate billing or provision paid resources.

## 19. AUTOMATION SCHEDULING

Support:

- Configurable working hours
- Weekend mode
- Vacation mode
- Do-not-disturb mode
- Per-contact schedules
- Automatic pause expiration
- Daily conversation summaries
- Pending approval reminders

Use the user's configurable timezone.

Default owner timezone:

Asia/Kolkata

Store timestamps in UTC and display them using
the configured local timezone.

Prevent scheduled automation from bypassing contact
permissions or provider restrictions.

## 20. OBSERVABILITY

Implement:

- Structured application logs
- Request correlation identifiers
- Health endpoints
- Readiness endpoints
- Database connection health
- Redis connection health
- AI provider health
- Worker health
- Platform integration health
- Processing latency
- Inference latency
- Message delivery metrics
- Queue statistics
- Error counters
- Daily usage counters

Redact credentials and sensitive message data.

Ensure errors are actionable without exposing secrets.

## 21. PROJECT STRUCTURE

Use this structure as a baseline and adapt it to the
existing implementation if source code is recovered.

SocialPilot-AI/
    backend/
        app/
            api/
            core/
            models/
            schemas/
            services/
            providers/
            ai/
            automation/
            security/
            workers/
            repositories/
            main.py
        migrations/
        tests/
        pyproject.toml
        Dockerfile

    frontend/
        src/
            components/
            pages/
            hooks/
            services/
            layouts/
            types/
            stores/
        tests/
        package.json
        Dockerfile

    mobile/
        app/
        components/
        services/
        hooks/
        types/
        package.json

    infrastructure/
        caddy/
        scripts/
        monitoring/

    docs/
        ENVIRONMENT_REPORT.md
        SYSTEM_ARCHITECTURE.md
        PLATFORM_CAPABILITIES.md
        API_DOCUMENTATION.md
        SECURITY_MODEL.md
        IMPLEMENTATION_TRACKER.md
        DEVELOPMENT_GUIDE.md
        DEPLOYMENT_GUIDE.md
        BACKUP_RESTORE_GUIDE.md
        TEST_REPORT.md

    .github/
        workflows/

    .env.example
    .gitignore
    compose.yaml
    compose.dev.yaml
    README.md

## 22. API ENDPOINTS

Implement appropriate versioned endpoints.

Suggested API structure:

/api/v1/auth
/api/v1/users
/api/v1/dashboard
/api/v1/platforms
/api/v1/connections
/api/v1/contacts
/api/v1/conversations
/api/v1/messages
/api/v1/rules
/api/v1/approvals
/api/v1/ai/settings
/api/v1/ai/usage
/api/v1/notifications
/api/v1/audit
/api/v1/privacy
/api/v1/system/health
/api/v1/automation/emergency-stop
/api/v1/webhooks/telegram
/api/v1/webhooks/instagram
/api/v1/webhooks/whatsapp

Generate OpenAPI documentation.

Apply authentication and authorization to every
non-public endpoint.

Webhook endpoints must implement provider-specific
authentication and verification.

Do not expose sensitive integration settings through
generic read endpoints.

## 23. TESTING REQUIREMENTS

Implement comprehensive tests for:

### Backend

- Authentication
- Session revocation
- Authorization
- Tenant isolation
- Database migrations
- Contact creation
- Contact exclusion
- Rule precedence
- Contact allowlist
- Unknown-contact policy
- Per-contact custom instructions
- Manual takeover
- Emergency stop
- Daily request limits
- Concurrent budget enforcement
- Duplicate webhook events
- Invalid webhook authenticity
- Message ordering
- Connection revocation
- Stale outbound jobs
- Approval flow
- Data retention
- Data deletion

### AI

- English reply generation
- Telugu reply generation
- Hindi and Hinglish classification
- Recruiter message classification
- Advertising classification
- Business enquiry classification
- Suspicious message classification
- Invalid structured response
- Model timeout
- Rate-limit response
- API error handling
- Budget exhaustion
- Prompt injection resistance
- Sensitive data redaction

Mock tests verify integration behavior, not actual
NVIDIA model accuracy.

Do not claim real model-quality verification until
approved live inference tests are executed.

### Frontend

- Authentication flow
- Dashboard rendering
- Contact management
- Automation rule editing
- Approval workflow
- Platform settings
- Emergency stop
- Error handling
- Responsive layout

### Integration

- Mock webhook processing
- Database persistence
- Queue processing
- Provider adapter behavior
- Outbound delivery authorization
- Duplicate-delivery prevention

### Critical acceptance criteria

1. Excluded contact generates zero LLM requests.
2. Excluded contact generates zero automated replies.
3. Emergency stop prevents future outbound delivery.
4. Revoked connections cannot send messages.
5. Draft-only mode never sends automatically.
6. Invalid webhook events are rejected.
7. Duplicate events do not produce duplicate replies.
8. Cross-tenant data access is denied.
9. AI failure does not trigger unauthorized replies.
10. Live inference is disabled by default.
11. Dry-run mode prevents real outbound messaging.

Execute actual tests.

Never fabricate passing test counts.

Distinguish offline verification from live verification.

## 24. DOCKER AND DEPLOYMENT

Create:

- Backend Dockerfile
- Frontend Dockerfile
- Docker Compose production configuration
- Docker Compose development configuration
- PostgreSQL service configuration
- Redis service configuration
- Background worker configuration
- Caddy reverse proxy configuration
- Environment variable templates
- Container health checks
- Backup scripts
- Restore scripts

Support:

- linux/arm64
- linux/amd64

Run containers with least privilege.

Keep internal services private inside the Docker network.

Use persistent volumes where required.

Configure appropriate resource limits.

Prepare HTTPS configuration for authorized deployment.

Do not change existing server services without inspection
and permission.

Do not:

- Provision paid resources
- Change firewall rules
- Modify SSH configuration
- Change public DNS
- Register live webhooks
- Expose the service publicly
- Create live platform connections
- Make real API inference calls
- Send actual messages

without my explicit authorization.

Use local or loopback testing with mock integrations
until the live deployment checkpoint.

## 25. GITHUB AND PROJECT PERSISTENCE

Check whether a Git repository already exists.

If present, preserve its history.

If absent, initialize a local Git repository where
appropriate.

Maintain a secure .gitignore that excludes:

- .env files
- API keys
- Access tokens
- Private keys
- Private databases
- Local user data
- node_modules
- Virtual environments
- Build artifacts
- Test caches

Prepare GitHub Actions for:

- Backend linting
- Backend tests
- Frontend linting
- Frontend tests
- Type checking
- Build verification
- Docker image configuration validation

Do not create or push a remote GitHub repository without
my authorization.

At each major verified milestone:

- Update the implementation tracker.
- Preserve the verified source files.
- Create a sanitized source archive.
- Exclude secrets and private user data.
- Scan the archive for exposed credentials.
- Save the archive to ChatGPT Library when available.

Use stable archive naming, for example:

SocialPilot-AI-Phase-01.zip
SocialPilot-AI-Phase-02.zip

Create a final SocialPilot-AI.zip after MVP verification.

Do not rely solely on the current temporary workspace
for project persistence.

## 26. IMPLEMENTATION ROADMAP

### PHASE 0 — Discovery and planning

- Recover existing source if available.
- Inspect the remote environment.
- Verify official platform API documentation.
- Document platform constraints.
- Establish project structure.
- Create architecture and implementation tracker.

### PHASE 1 — Backend foundation

- FastAPI application
- Configuration management
- PostgreSQL models
- Database migrations
- Authentication
- User preferences
- Authorization
- Core tests

### PHASE 2 — Automation foundation

- Contact management
- Contact permission engine
- Automation rule engine
- Message normalization
- Mock messaging provider
- Emergency stop
- Manual takeover
- Permission tests

### PHASE 3 — NVIDIA NIM integration

- Default openai/gpt-oss-20b configuration
- Mock inference provider
- Hosted inference adapter
- Structured responses
- Intent classification
- Context management
- Daily budget enforcement
- AI error handling
- Offline inference integration tests

### PHASE 4 — Message processing

- Webhook pipeline
- Event deduplication
- Conversation handling
- Draft generation
- Approval workflow
- Outbox implementation
- Background worker
- Delivery authorization
- Integration tests

### PHASE 5 — Telegram integration

- Official Telegram Bot API adapter
- Connected business bot support
- Connection permissions
- Conversation restrictions
- Webhook verification
- Offline provider tests

### PHASE 6 — Web application

- Authentication UI
- Dashboard
- Unified inbox
- Contacts
- Automation settings
- Approval queue
- AI settings
- Activity logs
- Responsive design
- Frontend tests

### PHASE 7 — Mobile application

- Android-first Expo application
- Authentication
- Dashboard
- Inbox
- Contact settings
- Approval queue
- Emergency stop
- Mobile build validation where available

### PHASE 8 — Instagram integration

- Verify eligibility and official API requirements
- Provider adapter
- Authentication support
- Webhook handling
- Permission enforcement
- Offline integration tests

### PHASE 9 — Conditional WhatsApp integration

- Verify current applicable terms
- Determine permitted business use cases
- Implement only eligible functionality
- Document unsupported functionality
- Keep prohibited use cases disabled

### PHASE 10 — Production hardening

- Security audit
- Tenant isolation verification
- Full regression tests
- Load and concurrency tests
- Dependency review
- Docker packaging
- Backup and restore validation
- ARM64 deployment preparation
- Documentation

### PHASE 11 — Live integration readiness

Prepare instructions for:

- NVIDIA NIM API key setup
- Telegram BotFather configuration
- Telegram connected business bot setup
- Eligible Instagram developer setup
- Eligible WhatsApp business setup
- Remote deployment
- HTTPS and webhook registration
- Initial single-contact live testing

Pause before live activation and request my approval.

## 27. IMPLEMENTATION TRACKING

Maintain docs/IMPLEMENTATION_TRACKER.md.

Every feature must have one of these statuses:

- NOT_STARTED
- IN_PROGRESS
- IMPLEMENTED
- OFFLINE_VERIFIED
- LIVE_VERIFIED
- BLOCKED

For each phase record:

- Feature name
- Implementation status
- Files created
- Files modified
- Dependencies
- Tests executed
- Actual test results
- Known limitations
- Remaining work
- Acceptance criteria
- Next actions

Record honest progress.

Do not mark offline-tested integrations as live verified.

Do not use an arbitrary percentage as proof of
production readiness.

## 28. EXECUTION INSTRUCTIONS

Execute autonomously through every safe implementation
phase.

For every phase:

1. Investigate existing requirements.
2. Inspect relevant source files.
3. Design a focused implementation plan.
4. Implement actual code.
5. Run targeted tests.
6. Resolve discovered failures.
7. Run relevant regression tests.
8. Update documentation.
9. Update the implementation tracker.
10. Preserve the verified checkpoint.
11. Continue to the next safe phase.

Do not stop after creating empty folders,
placeholder files or architecture diagrams.

Do not repeatedly ask for minor engineering decisions.

Use reasonable, documented defaults.

Pause only when:

- Required credentials are missing for a live test.
- A platform capability is restricted or uncertain.
- An external side effect requires authorization.
- A consequential infrastructure decision is needed.
- A genuine environment limitation blocks further work.

Continue independent offline work wherever possible.

If a phase is blocked, document the blocker and proceed
with unrelated safe tasks.

## 29. FINAL DELIVERABLES

Deliver:

1. Complete available SocialPilot AI source code.
2. Working FastAPI backend.
3. Responsive web dashboard.
4. Android-first mobile application source.
5. NVIDIA NIM integration adapter.
6. Telegram integration.
7. Eligible Instagram integration.
8. Conditional WhatsApp integration.
9. Database models and migrations.
10. Background worker.
11. Automated tests.
12. Docker Compose configuration.
13. ARM64 deployment artifacts.
14. Security documentation.
15. API documentation.
16. Deployment instructions.
17. Backup and restore instructions.
18. Feature verification matrix.
19. Implementation tracker.
20. Sanitized SocialPilot-AI.zip.

In the final execution report provide:

- Actual implementation summary
- Repository structure
- Verified features
- Unverified features
- Exact test counts
- Test failures and skipped tests
- Platform restrictions
- Security findings
- Resource requirements
- Development startup commands
- Production startup commands
- Remaining live setup steps

Do not claim production readiness unless the required
acceptance criteria have actually been verified.

## 30. INITIAL SAFETY STATE

Maintain:

LLM_PROVIDER=mock
NVIDIA_MODEL=openai/gpt-oss-20b
AUTOMATION_ENABLED=false
DRY_RUN=true

No real messages.
No live NVIDIA NIM requests.
No unsolicited outreach.
No paid resource provisioning.
No public deployment without explicit approval.

Begin now with Phase 0.

Attempt source recovery first.

If source recovery fails, start a fresh implementation
using this complete specification and continue through
all safe development phases.

```