# Money Friend campaign workspace

React dashboard and Python FastAPI backend for 21 WhatsApp loan, insurance and real estate agent partnership campaigns. The 13 marketing campaigns have English and Hindi openings with campaign images. Eight English-only Utility campaigns appear first and use text openings with dashboard-only icons. They cover Home Loan, Personal Loan, Business Loan, Health Insurance, Life Insurance, Insurance Options, Loan Options and Real Estate Agent Partnership. Each Utility campaign reuses its corresponding product's follow-up flow. Subsequent questions use interactive messages inside the customer-service window, then hand over to the team. The runtime catalogue defines the exact opening messages and buttons.

The source, dependency locks, deployment configuration, assets and active frontend build were compared with the VPS and running Docker image on 30 November 2026. The current deployed image is `moneyfriend-prod-app:customer-search-20261106T054448Z`. The repository also includes local development scripts and design/reference documents. Dated documents describe earlier versions; `flows/runtime_flow_v1.json` is the current message and workflow definition.

## Prepare a new repository

Commit the source, dependency locks, assets, tests and deployment files. The ignore rules exclude local `.env` files, customer databases, imports, credentials, output archives, caches, virtual environments and compiled dashboard files. `.env.example` contains placeholders and public integration identifiers only. Production secrets remain outside the source tree at `/opt/moneyfriend/secrets/app.env`.

The directory has no Git repository or remote configured. From this directory, after creating an empty repository in Gitea:

```sh
git init -b main
git add .
git diff --cached --stat
git commit -m "Import current Money Friend application"
git remote add origin <your-gitea-repository-url>
git push -u origin main
```

The compiled dashboard is rebuilt by the Dockerfile from `frontend/package-lock.json` and `frontend/src/`. The Python environment is installed from `backend/requirements.lock.txt`. Follow the local development instructions below to build and test a clean checkout.

## Open the running application

- Dashboard: https://moneyfriend.13-140-170-213.sslip.io
- Money Friend WABA callback: https://moneyfriend.13-140-170-213.sslip.io/webhooks/monyfriend
- Dashboard credentials: `data/dashboard-login.txt` (private, ignored by Git; credentials retained on VPS).
- Callback verification token: `data/whatsapp-webhook-setup.txt` (private, ignored by Git).

Docker API and one worker run on the VPS in `/opt/moneyfriend`. The WABA-specific callback override uses this HTTPS address; the shared Meta app callback and the other project remain unchanged. Local Money Friend API and worker are stopped to avoid duplicate sends. See [deployment and template-update instructions](deploy/README.md). The local ngrok scripts below are for development; the deployed app does not depend on this computer remaining awake.

## Test every campaign without sending messages

Sign in, open **Flow test lab**, choose a supported language, then click **Test this flow** for a campaign card. Its embedded conversation preview lets you use the customer simulator buttons or type a response. Inbox includes conversations with at least one qualifying customer response and updates automatically. Unanswered and STOP-only conversations are filtered out. The lead contains the answers and callback/chat preference. Open Leads to assign a team member, add notes and update the status. The human reply composer takes over from the bot. Close a conversation when finished.

Administrators and managers can use **Find a customer** on Overview. Enter at least two characters from a name or phone number. The search returns up to 25 matches and accepts formatted phone numbers. Results show opt-out status and the last customer reply.

Simulated conversations are labelled and never call Meta, establish a real customer-service window, record an actual campaign send, or opt a real contact out. Simulator Stop closes only that simulated conversation. Test lab customers use reserved synthetic `+999…` numbers.

## Test the Excel workflow

Download the blank `.xlsx` from Audience imports. Headers go in row 1; one recipient per row:

| Column | Format |
| --- | --- |
| name | Required text name, up to 200 characters; must be unique within the uploaded worksheet |
| phone | Required. Country code and number as **text**, e.g. a full `+91…` number |
| language | `en` or `hi`; blank uses the campaign default |

The dashboard maps just these three fields. Earlier opt-outs persist across imports. No additional batch details are required.

Only `.xlsx` is accepted, up to 10 MB and 10,000 recipients. Empty/invalid names and all occurrences of repeated names are excluded, as are invalid numbers, duplicate phone rows, unsupported languages and formulas in mapped fields. Name comparison ignores capitalization, extra whitespace and Unicode presentation differences. Repeated names are checked within the selected worksheet, not against historical contacts. These checks apply to new validation only; existing imports and contacts are unchanged. Review excluded rows and their reasons in the campaign preview, then use the existing confirmation to launch for eligible recipients only. Export all exclusions to CSV if needed.

Upload → map worksheet/columns → validate → Campaigns → choose a campaign → choose audience/language/mode → preview → review exclusions → launch. English-only Utility campaigns exclude recipients explicitly tagged Hindi; a blank language uses the selected default. Changes to the audience or template invalidate the preview. Repeated launch requests use an idempotency key.

`data/UI-simulation-only.xlsx` is a small local UI-verification fixture with reserved fictional US numbers. **Use it only in Simulation mode.**

## Controlled WhatsApp testing

In **WhatsApp setup**, check the App Secret, token, phone ID and WABA ID. Template sync checks approval, the configured category and header format, exact body/footer and quick-reply labels/order. Template names and Meta language codes can be edited independently of their local campaign key. Campaign media can be uploaded individually or together for image-header templates; IDs remain on the server.

For repeated live tests, add up to ten internal WhatsApp numbers to the test-number field and save. Enable live sending, confirm the General Insurance menu products if applicable, and keep the global pause off. In Campaigns, select **Live** and **Internal test campaign**. Only the designated numbers are eligible; only the one-day frequency cooldown is bypassed. Opt-outs, active conversations, template readiness and service-window checks remain in effect. Close each test conversation before launching another campaign to the same number. Stop is a real promotional opt-out in live tests and persists across campaigns.

Live is the default campaign mode and live sending is enabled for the current VPS setup. Simulation remains available explicitly for offline testing. The number-quality monitor checks Meta every two minutes for information only. Quality rating, stale checks and failed checks never block or automatically pause campaigns.

Normal live campaigns exclude opted-out contacts and active conversations, and apply a one-day (24-hour) cross-campaign cooldown. Template approvals must have been refreshed within the preceding hour. Outbound messages are paced by a shared database send slot (default one second); Meta rejection, account limits and customer-level delivery restrictions can still prevent delivery. API acceptance is reported as **submitted**, with sent/delivered/read/failed states coming from webhooks. Uncertain sends are held for reconciliation rather than automatically resent. There is no automatic reminder to silent recipients.

Keep Meta’s `messages` subscription and the app’s WABA subscription enabled. GET callback verification uses our verify token. POST webhook authentication uses the **Meta App Secret**, independently of the server-side access token for sending, template reads and media uploads. Raw signed events are persisted with a deduplicated job before acknowledgement; inbound message IDs and delivery events are also deduplicated.

## Run locally for development (VPS workers must be stopped first)

From this project directory, in separate terminals:

```sh
./scripts/run-local.sh
.venv/bin/python -m backend.app.worker
./scripts/run-gateway.sh
./scripts/run-shared-tunnel.sh
```

The dashboard build is served by FastAPI on the same origin, with cookie authentication and CSRF checks. For frontend development use `npm run dev --prefix frontend` at port 5173; Vite proxies authenticated API/media requests to FastAPI. Rebuild the dashboard with `npm run build --prefix frontend`. For a clean dependency install use `npm ci --prefix frontend` and `.venv/bin/pip install -r backend/requirements.lock.txt` after creating a Python virtual environment.

The ngrok agent points to the local routing gateway on port 8002. Only `/webhooks/monyfriend` forwards to Money Friend on 8001. Every other public path, including the other project's existing `/webhooks/whatsapp`, forwards to the chatbot on 8000. Both backends must be running. Requests are streamed without changing webhook bytes or signatures; unavailable services return 502 rather than routing a webhook to the wrong app. Update only Money Friend's callback in Meta to the new path; its verify token and App Secret are unchanged. Do not point two ngrok endpoints with the same hostname directly at different projects.

## Architecture and source of truth

- `frontend/src/main.jsx`: dashboard, campaign review, imports, test lab, inbox, leads, integration and roles.
- `backend/app/api.py`: authenticated dashboard endpoints.
- `backend/app/flows.py`: deterministic, versioned conversation transitions and webhook processing.
- `backend/app/worker.py`: durable database outbox, send pacing, crash recovery and uncertainty handling. Run **one** local worker with SQLite.
- `backend/app/models.py`: contacts, imports, campaigns, immutable flow snapshots, conversations, leads, messages, delivery events, jobs and audit.
- `flows/runtime_flow_v1.json`: active runtime catalogue, with matching opening/follow-up CSV reference catalogues in `docs/`.
- `docs/COMPLETED_CUSTOMER_FLOWS.md`: reviewed interaction design, including the proposed short flows.
- `assets/brand/money-friend-logo-original.png`: newly supplied Money Friend dashboard logo, preserved unchanged. Dashboard styling frames out the excess white margins.
- `assets/campaigns/moneyfriend-12x7-2026-10-07/`: 26 Money Friend media assets, including English/Hindi partner images; 1200×700 (12:7) with extra top and bottom padding.

`flows/runtime_flow_v1.json` is the sole runtime flow catalogue. Obsolete draft catalogues and one-off image-generation scripts have been removed.

Admin controls integration and users. Managers control imports, campaigns, contacts and all leads. Executives can access only assigned leads/conversations and reply inside the service window. App credentials are encrypted in the database when saved through the UI; tokens are never returned by the settings API. The webhook verify token is visible only to an authenticated admin. Swagger/OpenAPI are disabled on the public server.

## Verification and deployment boundary

```sh
.venv/bin/python -m pytest backend/tests -q
.venv/bin/python -m ruff check backend/app
npm run build --prefix frontend
```

Tests run against an isolated temporary database and test credentials. They traverse campaign options in both languages, verify all 26 main language paths through the HTTP API, Stop handling, stale/duplicate replies, three-column imports and opt-out persistence, authentication/CSRF/role access, signed webhook persistence, submission-vs-delivery, service-window holds, uncertainty recovery, test-number limits and a 2,000-recipient simulation. No tests send real WhatsApp messages.

The current VPS deployment retains SQLite WAL, one API process and one database worker in isolated Docker containers, with TLS, resource limits, health checks and daily backups. This is a single-server deployment. For horizontal scaling, migrate to PostgreSQL and perform capacity validation before adding workers. The SQLAlchemy database layer accepts `DATABASE_URL=postgresql+psycopg://…`, but a production PostgreSQL migration and capacity test have not been performed here. Celery/Redis are available dependencies for that deployment stage; they are not the local job runner. Safeguards reduce unwanted messaging; they cannot guarantee Meta or recipients will never block a number.

## Upload simplification (3 October 2026)

The upload contract is now only name, phone and language. The four earlier consent fields, shared batch inputs, consent table, consent eligibility checks and import-row metadata were removed. `assets/monyfriend-recipients.xlsx` is the single-sheet download template. The latest uploaded workbook was reduced to these three columns without changing its recipients or language preferences. `scripts/migrate-simple-upload.py` applies the one-time local SQLite migration while the API and worker are stopped; originals are kept privately in `data/`. Phone-health reporting is informational. Campaign launches remain explicit, idempotent and paced; uploading a sheet alone does not send messages.

The cooldown can be updated with `CAMPAIGN_FREQUENCY_DAYS` in `.env`; restart the API and worker after changing it. The current value is `1`, measured from the last real campaign submission.

## Real estate agent partnerships

The 13th campaign, **Real Estate Agent Partnership**, uses `monyfriend_agent_partnership_intro_v1` in English and Hindi. Discuss Partnership asks Call Me / Chat Here; Help a Client asks Loan / Insurance; Request a Call goes directly to callback handover. Each choice is saved in the lead. See `docs/AGENT_PARTNERSHIP.md` for exact bilingual copy, image paths, buttons and activation steps. English and Hindi openings each use their dedicated partnership image. Startup adds the two bindings without changing existing records. Each language still requires its own Meta approval and exact content match before live sending.
