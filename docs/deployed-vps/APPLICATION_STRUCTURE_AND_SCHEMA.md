# Money Friend — deployed VPS structure and schema

Inspected directly on the VPS at **2026-10-08T11:28:24.785778+05:30**. This is the deployed structure, not a proposed architecture. File names and table definitions are included; file contents containing secrets and customer records are excluded.

The host/image trees and image tag below incorporate the legacy-image removal on **8 October 2026**. Database definitions retain the original inspection timestamp; generated uploads, logs and backups can change.

## Running deployment

| Item | Actual deployed value |
|---|---|
| VPS | `13.140.170.213` |
| Public origin | https://moneyfriend.13-140-170-213.sslip.io |
| Callback | https://moneyfriend.13-140-170-213.sslip.io/webhooks/monyfriend |
| Compose project | `moneyfriend-prod` |
| Docker image | `moneyfriend-prod-app:20261008-clean-images` |
| API container | `moneyfriend-prod-api-1` |
| Worker container | `moneyfriend-prod-worker-1` |
| Internal server | Uvicorn/FastAPI, one process, container port 8000 |
| Host binding | `127.0.0.1:18001 → 8000/tcp` |
| Reverse proxy | Host Nginx, HTTPS 443; HTTP 80 redirects to HTTPS |
| Database | SQLite 3.40.1 inside the running image, `wal` journal mode, 18 tables |
| Persistent mount | `/opt/moneyfriend/data → /app/data`, shared by API and worker |
| Process identity | UID/GID `10001:10001` |
| Image filesystem | Read-only; writable mounted data and `/tmp` tmpfs |
| Queue | Database `jobs` table, one Python worker |
| Frontend | React/JavaScript, built by Vite; served by FastAPI |
| Flows | 13 campaigns × English/Hindi = 26 template bindings; 31 follow-up nodes |

The installed dependencies include optional PostgreSQL and Celery/Redis packages, but this deployment uses SQLite and the database job runner.

```mermaid
flowchart LR
  B[Browser / React] --> N[Nginx HTTPS 443]
  N --> A[FastAPI container 8000]
  A <--> D[(SQLite WAL /app/data/monyfriend.db)]
  W[Python worker] <--> D
  W --> M[Meta WhatsApp API]
  M -->|Signed webhook| N
```

## Exact host file tree

This includes the source/build context, mounted application data, deployment records and backups. Files under data/imports have generated names. Generated data and backup files can change after this inspection.

```text
/opt/moneyfriend/
├── app/
│   ├── assets/
│   │   ├── brand/
│   │   │   └── money-friend-logo-original.png
│   │   ├── campaigns/
│   │   │   ├── moneyfriend-12x7-2026-10-07/
│   │   │   │   ├── English/
│   │   │   │   │   ├── moneyfriend-business-loan-en-12x7-v3.png
│   │   │   │   │   ├── moneyfriend-education-loan-en-12x7-v3.png
│   │   │   │   │   ├── moneyfriend-general-insurance-en-12x7-v3.png
│   │   │   │   │   ├── moneyfriend-health-insurance-en-12x7-v3.png
│   │   │   │   │   ├── moneyfriend-home-loan-en-12x7-v3.png
│   │   │   │   │   ├── moneyfriend-insurance-en-12x7-v3.png
│   │   │   │   │   ├── moneyfriend-life-insurance-en-12x7-v3.png
│   │   │   │   │   ├── moneyfriend-loan-against-property-en-12x7-v3.png
│   │   │   │   │   ├── moneyfriend-loans-en-12x7-v3.png
│   │   │   │   │   ├── moneyfriend-loans-insurance-en-12x7-v3.png
│   │   │   │   │   ├── moneyfriend-partner-en-12x7-v2.png
│   │   │   │   │   ├── moneyfriend-personal-loan-en-12x7-v3.png
│   │   │   │   │   └── moneyfriend-vehicle-loan-en-12x7-v3.png
│   │   │   │   ├── Hindi/
│   │   │   │   │   ├── moneyfriend-business-loan-hi-12x7-v3.png
│   │   │   │   │   ├── moneyfriend-education-loan-hi-12x7-v3.png
│   │   │   │   │   ├── moneyfriend-general-insurance-hi-12x7-v3.png
│   │   │   │   │   ├── moneyfriend-health-insurance-hi-12x7-v3.png
│   │   │   │   │   ├── moneyfriend-home-loan-hi-12x7-v3.png
│   │   │   │   │   ├── moneyfriend-insurance-hi-12x7-v3.png
│   │   │   │   │   ├── moneyfriend-life-insurance-hi-12x7-v3.png
│   │   │   │   │   ├── moneyfriend-loan-against-property-hi-12x7-v3.png
│   │   │   │   │   ├── moneyfriend-loans-hi-12x7-v3.png
│   │   │   │   │   ├── moneyfriend-loans-insurance-hi-12x7-v3.png
│   │   │   │   │   ├── moneyfriend-partner-hi-12x7-v1.png
│   │   │   │   │   ├── moneyfriend-personal-loan-hi-12x7-v3.png
│   │   │   │   │   └── moneyfriend-vehicle-loan-hi-12x7-v3.png
│   │   │   │   ├── README.md
│   │   │   │   ├── manifest.json
│   │   │   │   └── verification.json
│   │   │   └── partnership-2026-10-05/
│   │   │       └── monyfriend-partner-en-12x7-v1.png
│   │   └── monyfriend-recipients.xlsx
│   ├── backend/
│   │   ├── app/
│   │   │   ├── __init__.py
│   │   │   ├── api.py
│   │   │   ├── bootstrap.py
│   │   │   ├── campaigns.py
│   │   │   ├── catalogue.py
│   │   │   ├── config.py
│   │   │   ├── db.py
│   │   │   ├── flows.py
│   │   │   ├── gateway.py
│   │   │   ├── health.py
│   │   │   ├── imports.py
│   │   │   ├── main.py
│   │   │   ├── models.py
│   │   │   ├── security.py
│   │   │   ├── whatsapp.py
│   │   │   └── worker.py
│   │   ├── tests/
│   │   │   ├── conftest.py
│   │   │   ├── test_agent_partnership.py
│   │   │   ├── test_application.py
│   │   │   ├── test_campaign_cooldown.py
│   │   │   └── test_gateway.py
│   │   ├── requirements.lock.txt
│   │   └── requirements.txt
│   ├── deploy/
│   │   ├── README.md
│   │   ├── backup.py
│   │   ├── compose.yaml
│   │   ├── moneyfriend-backup.service
│   │   ├── moneyfriend-backup.timer
│   │   ├── nginx-http.conf
│   │   └── nginx-https.conf
│   ├── flows/
│   │   └── runtime_flow_v1.json
│   ├── frontend/
│   │   ├── src/
│   │   │   ├── main.jsx
│   │   │   └── styles.css
│   │   ├── index.html
│   │   ├── package-lock.json
│   │   ├── package.json
│   │   └── vite.config.js
│   ├── .dockerignore
│   ├── Dockerfile
│   └── README.md
├── backups/
│   ├── moneyfriend-backup-20261007T121744Z.tar.gz
│   ├── moneyfriend-backup-20261007T130428Z.tar.gz
│   └── moneyfriend-backup-20261007T203002Z.tar.gz
├── data/
│   ├── imports/
│   │   ├── 001f31051a15b331494a09694b776eec.xlsx
│   │   ├── 04224f17347e07432c7b1b8fe8fb0857.xlsx
│   │   ├── 0ed1de4b6bde178cd07b2c6afbd03116.xlsx
│   │   ├── 17d98d98b51a44f9e60227eb133be1aa.xlsx
│   │   ├── 17eb7e6d82070b0448ae6cd2a5e4b3a3.xlsx
│   │   ├── 19c4f1e2f1c6330e67f1be546884225e.xlsx
│   │   ├── 19e611341e49307c4c76ec849b765ffa.xlsx
│   │   ├── 201c3b7bcec8bc81eee4cc522d07e8eb.xlsx
│   │   ├── 20fe6e8e29406b716353dc5d7b2b0415.xlsx
│   │   ├── 2737a917e7e9c8a572ac9a020c21c620.xlsx
│   │   ├── 2b963a43b23f6055c0bd8d917beddda5.xlsx
│   │   ├── 2bacd3aa3cc53b9b6842618b07dd533d.xlsx
│   │   ├── 2cb11593ea7de7bed4bbba76341470bf.xlsx
│   │   ├── 3268a6e4ede54de56bb7630b1906e44e.xlsx
│   │   ├── 374205f092eeabfaa426dfef6472df5d.xlsx
│   │   ├── 3a4285e021cf9933373cea744f1dd501.xlsx
│   │   ├── 3b2f9456062fd4a5b400a1b427c8d270.xlsx
│   │   ├── 3fb56c84f22b18b1339c9232cf8dd778.xlsx
│   │   ├── 4662c982414057475e7e3a353d0e94a8.xlsx
│   │   ├── 4de5441e496f9330d047f773fbe4ab44.xlsx
│   │   ├── 598524e4d14bc83176fcd8ee93ae9f74.xlsx
│   │   ├── 5b28ccae9931375e611dbee245272979.xlsx
│   │   ├── 5d490d41a5e4ea201774603be906e076.xlsx
│   │   ├── 6810d7d4c20b996ce4dd266e36b0898e.xlsx
│   │   ├── 6d759abe9a45293450114ef6ede15847.xlsx
│   │   ├── 71ead11c510d1683b90f6be9e0cbf1b2.xlsx
│   │   ├── 7b33eaecd8ebd883d9175c21bfb7c405.xlsx
│   │   ├── 81986c2704853b106131b6ade8cfe3b7.xlsx
│   │   ├── 894b1ec18056268140116759847d6635.xlsx
│   │   ├── 8b52b54d9d3ba5bbed1f5d519c253ea4.xlsx
│   │   ├── 95c0f368fbe4902ba160a85947a56d02.xlsx
│   │   ├── 9a910d4ef0ba7710aae7e745c39692ff.xlsx
│   │   ├── 9c4a5ed0368a59c66de2da4af5a76469.xlsx
│   │   ├── a34a4d3f1a7e7640b68609860e42f918.xlsx
│   │   ├── a79a4d8c51a80252589893372051513e.xlsx
│   │   ├── a91a362c08ce459030d212bea305cc52.xlsx
│   │   ├── a9d3b56043f7b751112a06923651361f.xlsx
│   │   ├── b67558a47c42762b270a534471832c12.xlsx
│   │   ├── b8d8537697618e7122adf0748e8f6e8d.xlsx
│   │   ├── c2f45120f19fd9defe5439f62866621d.xlsx
│   │   ├── caf67ff437393e2dc67661a7088ed261.xlsx
│   │   ├── cc4812cae1f636e58bb3af859aac63fe.xlsx
│   │   ├── cc84542cb8ed71a3d78967f928f3cebd.xlsx
│   │   ├── ce3007c0bf0d617d09d53ff56e772fa4.xlsx
│   │   ├── d0f7fdf148260fe274a2cc1b4974d16b.xlsx
│   │   ├── e234d54d417881a5e248d0c9029abacb.xlsx
│   │   ├── e50528d81a1ff25bf309e152162195b5.xlsx
│   │   ├── e70934fe051baaa6afa4bb280c4dcfc5.xlsx
│   │   ├── eba33972feb155191d330d61e0b0c6c1.xlsx
│   │   ├── f22a59e68d45fd47d7beba5f0268eb30.xlsx
│   │   ├── f821977662f258eb218bc782a422e62a.xlsx
│   │   └── f905b78d5e7b626224b81ab6660316f5.xlsx
│   ├── monyfriend.db
│   ├── monyfriend.db-shm
│   ├── monyfriend.db-wal
│   └── worker-heartbeat
├── deployment/
│   ├── branding-build-20261007.log
│   ├── catalogue-before-branding-20261007.json
│   ├── catalogue-before-media-20261007.json
│   ├── containers-before-branding-20261007.txt
│   ├── existing-containers-before.txt
│   ├── existing-nginx-before.txt
│   ├── media-bindings-before-20261007.json
│   ├── media-build-20261007.log
│   ├── migration-manifest.json
│   └── permission-fix-build.log
├── secrets/
│   └── app.env
└── acme
```

The secrets file is `/opt/moneyfriend/secrets/app.env`; its values are not reproduced. The unused `Mony-Friend-24-Campaign-Images-12x7` directory was removed from the VPS host and deployed Docker image on 8 October 2026. Docker builds explicitly exclude this legacy directory. Current campaign headers use `moneyfriend-12x7-2026-10-07`.

## Exact application tree inside the Docker image

Both services use this image. Host source files are baked into the image; only data is bind-mounted. The frontend source/build tools remain in the host build context, while the image contains the compiled frontend. `/app/data` is listed separately because it is persistent live data, not image content.

```text
/app/
├── assets/
│   ├── brand/
│   │   └── money-friend-logo-original.png
│   ├── campaigns/
│   │   ├── moneyfriend-12x7-2026-10-07/
│   │   │   ├── English/
│   │   │   │   ├── moneyfriend-business-loan-en-12x7-v3.png
│   │   │   │   ├── moneyfriend-education-loan-en-12x7-v3.png
│   │   │   │   ├── moneyfriend-general-insurance-en-12x7-v3.png
│   │   │   │   ├── moneyfriend-health-insurance-en-12x7-v3.png
│   │   │   │   ├── moneyfriend-home-loan-en-12x7-v3.png
│   │   │   │   ├── moneyfriend-insurance-en-12x7-v3.png
│   │   │   │   ├── moneyfriend-life-insurance-en-12x7-v3.png
│   │   │   │   ├── moneyfriend-loan-against-property-en-12x7-v3.png
│   │   │   │   ├── moneyfriend-loans-en-12x7-v3.png
│   │   │   │   ├── moneyfriend-loans-insurance-en-12x7-v3.png
│   │   │   │   ├── moneyfriend-partner-en-12x7-v2.png
│   │   │   │   ├── moneyfriend-personal-loan-en-12x7-v3.png
│   │   │   │   └── moneyfriend-vehicle-loan-en-12x7-v3.png
│   │   │   ├── Hindi/
│   │   │   │   ├── moneyfriend-business-loan-hi-12x7-v3.png
│   │   │   │   ├── moneyfriend-education-loan-hi-12x7-v3.png
│   │   │   │   ├── moneyfriend-general-insurance-hi-12x7-v3.png
│   │   │   │   ├── moneyfriend-health-insurance-hi-12x7-v3.png
│   │   │   │   ├── moneyfriend-home-loan-hi-12x7-v3.png
│   │   │   │   ├── moneyfriend-insurance-hi-12x7-v3.png
│   │   │   │   ├── moneyfriend-life-insurance-hi-12x7-v3.png
│   │   │   │   ├── moneyfriend-loan-against-property-hi-12x7-v3.png
│   │   │   │   ├── moneyfriend-loans-hi-12x7-v3.png
│   │   │   │   ├── moneyfriend-loans-insurance-hi-12x7-v3.png
│   │   │   │   ├── moneyfriend-partner-hi-12x7-v1.png
│   │   │   │   ├── moneyfriend-personal-loan-hi-12x7-v3.png
│   │   │   │   └── moneyfriend-vehicle-loan-hi-12x7-v3.png
│   │   │   ├── README.md
│   │   │   ├── manifest.json
│   │   │   └── verification.json
│   │   └── partnership-2026-10-05/
│   │       └── monyfriend-partner-en-12x7-v1.png
│   └── monyfriend-recipients.xlsx
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── api.py
│   │   ├── bootstrap.py
│   │   ├── campaigns.py
│   │   ├── catalogue.py
│   │   ├── config.py
│   │   ├── db.py
│   │   ├── flows.py
│   │   ├── gateway.py
│   │   ├── health.py
│   │   ├── imports.py
│   │   ├── main.py
│   │   ├── models.py
│   │   ├── security.py
│   │   ├── whatsapp.py
│   │   └── worker.py
│   ├── tests/
│   │   ├── conftest.py
│   │   ├── test_agent_partnership.py
│   │   ├── test_application.py
│   │   ├── test_campaign_cooldown.py
│   │   └── test_gateway.py
│   ├── requirements.lock.txt
│   └── requirements.txt
├── flows/
│   └── runtime_flow_v1.json
└── frontend/
    └── dist/
        ├── assets/
        │   ├── index-BxQ1rOFx.css
        │   └── index-CUdayMxU.js
        └── index.html
```

Persistent path: `/app/data/` mirrors `/opt/moneyfriend/data/` in the host tree above. Standard OS/Python-installed dependency directories are outside this application tree.

## Host integration files outside /opt/moneyfriend

```text
/etc/nginx/sites-available/moneyfriend
/etc/nginx/sites-enabled/moneyfriend → /etc/nginx/sites-available/moneyfriend
/etc/systemd/system/moneyfriend-backup.service
/etc/systemd/system/moneyfriend-backup.timer
/etc/letsencrypt/live/moneyfriend-vps/fullchain.pem
/etc/letsencrypt/live/moneyfriend-vps/privkey.pem
```

The existing Certbot timer manages certificate renewal. The Money Friend backup timer runs daily at 02:00 Asia/Kolkata and retains seven backups. Private key and credential values are not included.

## Backend file responsibilities

| File in backend/app/ | Responsibility |
|---|---|
| `main.py` | FastAPI app, authentication routes, webhook verification/ingestion, static assets and dashboard serving |
| `api.py` | Authenticated dashboard endpoints for imports, campaigns, contacts, conversations, leads, settings and reports |
| `config.py` | Configuration types and environment loading |
| `db.py` | SQLAlchemy engine, sessions, SQLite WAL and foreign-key enforcement |
| `models.py` | SQLAlchemy table definitions |
| `bootstrap.py` | Database initialization and seed |
| `catalogue.py` | Loads runtime_flow_v1.json and seeds users/template bindings |
| `imports.py` | Workbook inspection, phone/language validation, import rows and job enqueueing |
| `campaigns.py` | Audience exclusions, template readiness and campaign metrics |
| `flows.py` | Versioned conversation transitions, lead creation and webhook processing |
| `worker.py` | Durable jobs, send pacing, payload preparation, recovery and Meta sends |
| `whatsapp.py` | Meta Graph API client, media upload, template listing and exact template comparison |
| `security.py` | Password/session/CSRF/role handling, encrypted settings and audit helper |
| `health.py` | WhatsApp number-quality monitoring |
| `gateway.py` | Legacy local development/shared-ngrok routing; not the VPS Nginx gateway |
| `__init__.py` | Package marker |

## Exact database schema

Source: live `sqlite_master`, `PRAGMA table_info`, `PRAGMA foreign_key_list`, `PRAGMA index_list` and `PRAGMA index_info`. SQL types below are the declarations stored in SQLite. `VARCHAR(n)` lengths and status values are generally enforced in application code rather than SQLite length/enum constraints. Dates are stored using UTC conventions. Most identifiers are UUID strings; webhook-event IDs are SHA-256 hashes. Defaults defined in Python are not automatically SQL DEFAULT clauses.

The complete executable table/index DDL is in [database-schema.sql](database-schema.sql). Foreign keys have `NO ACTION` update/delete behaviour; no cascading deletion is defined.

| Table | Purpose |
|---|---|
| `audit` | Administrative and operator action history |
| `campaigns` | A launch, its audience batch and immutable workflow snapshot |
| `conversations` | Bot/human conversation state, answers and workflow snapshot |
| `customers` | Contacts, language, opt-outs and last activity/send timestamps |
| `delivery_events` | Sent, delivered, read and failed receipts |
| `import_rows` | Individual validated or rejected spreadsheet rows |
| `imports` | Uploaded workbook metadata, mapping and validation summary |
| `jobs` | Durable database queue used by the worker |
| `lead_notes` | Human team notes attached to a lead |
| `leads` | Sales handover, qualification answers and assignment |
| `login_attempts` | Failed sign-in tracking |
| `login_sessions` | Authenticated sessions, CSRF tokens and expiry |
| `messages` | Inbound/outbound messages, wire payload and delivery/send state |
| `recipients` | One customer’s participation and status in a campaign |
| `settings` | Integration settings, switches and encrypted credentials |
| `template_bindings` | Campaign/language to Meta template and uploaded image ID |
| `users` | Dashboard accounts, roles and password hashes |
| `webhook_events` | Deduplicated signed Meta webhook payloads |

### audit

Administrative and operator action history.

| Column | SQL type | Nullable | Key / relationship | SQL default |
|---|---|---|---|---|
| `id` | `VARCHAR(36)` | No | PK | — |
| `user_id` | `VARCHAR(36)` | Yes | FK → `users.id` | — |
| `action` | `VARCHAR(100)` | No | — | — |
| `target` | `VARCHAR(100)` | No | — | — |
| `details` | `JSON` | No | — | — |
| `created_at` | `DATETIME` | No | — | — |

### campaigns

A launch, its audience batch and immutable workflow snapshot.

| Column | SQL type | Nullable | Key / relationship | SQL default |
|---|---|---|---|---|
| `id` | `VARCHAR(36)` | No | PK | — |
| `launch_key` | `VARCHAR(100)` | No | UNIQUE | — |
| `title` | `VARCHAR(200)` | No | — | — |
| `campaign_key` | `VARCHAR(60)` | No | — | — |
| `batch_id` | `VARCHAR(36)` | No | FK → `imports.id` | — |
| `state` | `VARCHAR(30)` | No | — | — |
| `mode` | `VARCHAR(20)` | No | — | — |
| `snapshot` | `JSON` | No | — | — |
| `default_language` | `VARCHAR(5)` | No | — | — |
| `user_id` | `VARCHAR(36)` | No | FK → `users.id` | — |
| `created_at` | `DATETIME` | No | — | — |

### conversations

Bot/human conversation state, answers and workflow snapshot.

| Column | SQL type | Nullable | Key / relationship | SQL default |
|---|---|---|---|---|
| `id` | `VARCHAR(36)` | No | PK | — |
| `customer_id` | `VARCHAR(36)` | No | FK → `customers.id` | — |
| `campaign_id` | `VARCHAR(36)` | Yes | FK → `campaigns.id` | — |
| `recipient_id` | `VARCHAR(36)` | Yes | FK → `recipients.id` | — |
| `product` | `VARCHAR(60)` | No | — | — |
| `language` | `VARCHAR(5)` | No | — | — |
| `node` | `VARCHAR(100)` | No | — | — |
| `version` | `INTEGER` | No | — | — |
| `mode` | `VARCHAR(20)` | No | — | — |
| `state` | `VARCHAR(30)` | No | — | — |
| `answers` | `JSON` | No | — | — |
| `flow_snapshot` | `JSON` | No | — | — |
| `resume_node` | `VARCHAR(100)` | No | — | — |
| `unclear_count` | `INTEGER` | No | — | — |
| `assigned_to` | `VARCHAR(36)` | Yes | FK → `users.id` | — |
| `created_at` | `DATETIME` | No | — | — |
| `updated_at` | `DATETIME` | No | — | — |

Indexes:
- `ix_conversations_updated_at` on `(updated_at)`.
- `ix_conversations_customer_id` on `(customer_id)`.

### customers

Contacts, language, opt-outs and last activity/send timestamps.

| Column | SQL type | Nullable | Key / relationship | SQL default |
|---|---|---|---|---|
| `id` | `VARCHAR(36)` | No | PK | — |
| `phone` | `VARCHAR(20)` | No | UNIQUE | — |
| `name` | `VARCHAR(200)` | No | — | — |
| `language` | `VARCHAR(5)` | No | — | — |
| `suppressed` | `BOOLEAN` | No | — | — |
| `suppression_reason` | `TEXT` | No | — | — |
| `last_campaign_at` | `DATETIME` | Yes | — | — |
| `last_inbound_at` | `DATETIME` | Yes | — | — |
| `created_at` | `DATETIME` | No | — | — |

### delivery_events

Sent, delivered, read and failed receipts.

| Column | SQL type | Nullable | Key / relationship | SQL default |
|---|---|---|---|---|
| `id` | `VARCHAR(64)` | No | PK | — |
| `provider_id` | `VARCHAR(200)` | No | — | — |
| `status` | `VARCHAR(30)` | No | — | — |
| `error` | `TEXT` | No | — | — |
| `timestamp` | `DATETIME` | No | — | — |

Indexes:
- `ix_delivery_events_provider_id` on `(provider_id)`.

### import_rows

Individual validated or rejected spreadsheet rows.

| Column | SQL type | Nullable | Key / relationship | SQL default |
|---|---|---|---|---|
| `id` | `VARCHAR(36)` | No | PK | — |
| `batch_id` | `VARCHAR(36)` | No | FK → `imports.id` | — |
| `row_number` | `INTEGER` | No | — | — |
| `customer_id` | `VARCHAR(36)` | Yes | FK → `customers.id` | — |
| `phone` | `VARCHAR(100)` | No | — | — |
| `name` | `VARCHAR(200)` | No | — | — |
| `language` | `VARCHAR(5)` | No | — | — |
| `reason` | `TEXT` | No | — | — |

Indexes:
- `ix_import_rows_batch_id` on `(batch_id)`.

### imports

Uploaded workbook metadata, mapping and validation summary.

| Column | SQL type | Nullable | Key / relationship | SQL default |
|---|---|---|---|---|
| `id` | `VARCHAR(36)` | No | PK | — |
| `filename` | `VARCHAR(250)` | No | — | — |
| `path` | `TEXT` | No | — | — |
| `status` | `VARCHAR(30)` | No | — | — |
| `worksheets` | `JSON` | No | — | — |
| `mapping` | `JSON` | No | — | — |
| `summary` | `JSON` | No | — | — |
| `error` | `TEXT` | No | — | — |
| `user_id` | `VARCHAR(36)` | No | FK → `users.id` | — |
| `created_at` | `DATETIME` | No | — | — |

### jobs

Durable database queue used by the worker.

| Column | SQL type | Nullable | Key / relationship | SQL default |
|---|---|---|---|---|
| `id` | `VARCHAR(36)` | No | PK | — |
| `dedupe_key` | `VARCHAR(200)` | No | UNIQUE | — |
| `kind` | `VARCHAR(30)` | No | — | — |
| `payload` | `JSON` | No | — | — |
| `state` | `VARCHAR(30)` | No | — | — |
| `available_at` | `DATETIME` | No | — | — |
| `attempts` | `INTEGER` | No | — | — |
| `error` | `TEXT` | No | — | — |
| `claimed_at` | `DATETIME` | Yes | — | — |

Indexes:
- `ix_jobs_available_at` on `(available_at)`.
- `ix_jobs_state` on `(state)`.

### lead_notes

Human team notes attached to a lead.

| Column | SQL type | Nullable | Key / relationship | SQL default |
|---|---|---|---|---|
| `id` | `VARCHAR(36)` | No | PK | — |
| `lead_id` | `VARCHAR(36)` | No | FK → `leads.id` | — |
| `user_id` | `VARCHAR(36)` | No | FK → `users.id` | — |
| `body` | `TEXT` | No | — | — |
| `created_at` | `DATETIME` | No | — | — |

Indexes:
- `ix_lead_notes_lead_id` on `(lead_id)`.

### leads

Sales handover, qualification answers and assignment.

| Column | SQL type | Nullable | Key / relationship | SQL default |
|---|---|---|---|---|
| `id` | `VARCHAR(36)` | No | PK | — |
| `conversation_id` | `VARCHAR(36)` | No | UNIQUE; FK → `conversations.id` | — |
| `customer_id` | `VARCHAR(36)` | No | FK → `customers.id` | — |
| `campaign_id` | `VARCHAR(36)` | Yes | FK → `campaigns.id` | — |
| `product` | `VARCHAR(60)` | No | — | — |
| `status` | `VARCHAR(30)` | No | — | — |
| `contact_preference` | `VARCHAR(30)` | No | — | — |
| `answers` | `JSON` | No | — | — |
| `assigned_to` | `VARCHAR(36)` | Yes | FK → `users.id` | — |
| `created_at` | `DATETIME` | No | — | — |

### login_attempts

Failed sign-in tracking.

| Column | SQL type | Nullable | Key / relationship | SQL default |
|---|---|---|---|---|
| `id` | `VARCHAR(36)` | No | PK | — |
| `ip` | `VARCHAR(100)` | No | — | — |
| `created_at` | `DATETIME` | No | — | — |

Indexes:
- `ix_login_attempts_ip` on `(ip)`.

### login_sessions

Authenticated sessions, CSRF tokens and expiry.

| Column | SQL type | Nullable | Key / relationship | SQL default |
|---|---|---|---|---|
| `id` | `VARCHAR(64)` | No | PK | — |
| `user_id` | `VARCHAR(36)` | No | FK → `users.id` | — |
| `csrf` | `VARCHAR(64)` | No | — | — |
| `expires_at` | `DATETIME` | No | — | — |

### messages

Inbound/outbound messages, wire payload and delivery/send state.

| Column | SQL type | Nullable | Key / relationship | SQL default |
|---|---|---|---|---|
| `id` | `VARCHAR(36)` | No | PK | — |
| `conversation_id` | `VARCHAR(36)` | Yes | FK → `conversations.id` | — |
| `customer_id` | `VARCHAR(36)` | No | FK → `customers.id` | — |
| `recipient_id` | `VARCHAR(36)` | Yes | FK → `recipients.id` | — |
| `direction` | `VARCHAR(10)` | No | — | — |
| `provider_id` | `VARCHAR(200)` | Yes | UNIQUE | — |
| `dedupe_key` | `VARCHAR(200)` | No | UNIQUE | — |
| `kind` | `VARCHAR(30)` | No | — | — |
| `body` | `TEXT` | No | — | — |
| `payload` | `JSON` | No | — | — |
| `state` | `VARCHAR(30)` | No | — | — |
| `error` | `TEXT` | No | — | — |
| `attempts` | `INTEGER` | No | — | — |
| `created_at` | `DATETIME` | No | — | — |
| `updated_at` | `DATETIME` | No | — | — |

Indexes:
- `ix_messages_conversation_id` on `(conversation_id)`.
- `ix_messages_customer_id` on `(customer_id)`.

### recipients

One customer’s participation and status in a campaign.

| Column | SQL type | Nullable | Key / relationship | SQL default |
|---|---|---|---|---|
| `id` | `VARCHAR(36)` | No | PK | — |
| `campaign_id` | `VARCHAR(36)` | No | FK → `campaigns.id` | — |
| `customer_id` | `VARCHAR(36)` | No | FK → `customers.id` | — |
| `language` | `VARCHAR(5)` | No | — | — |
| `state` | `VARCHAR(30)` | No | — | — |
| `reason` | `TEXT` | No | — | — |
| `responded` | `BOOLEAN` | No | — | — |

Composite UNIQUE: `(campaign_id, customer_id)`.

Indexes:
- `ix_recipients_customer_id` on `(customer_id)`.
- `ix_recipients_campaign_id` on `(campaign_id)`.

### settings

Integration settings, switches and encrypted credentials.

| Column | SQL type | Nullable | Key / relationship | SQL default |
|---|---|---|---|---|
| `key` | `VARCHAR(100)` | No | PK | — |
| `value` | `JSON` | No | — | — |

### template_bindings

Campaign/language to Meta template and uploaded image ID.

| Column | SQL type | Nullable | Key / relationship | SQL default |
|---|---|---|---|---|
| `id` | `VARCHAR(36)` | No | PK | — |
| `campaign_key` | `VARCHAR(60)` | No | — | — |
| `language` | `VARCHAR(5)` | No | — | — |
| `template_name` | `VARCHAR(100)` | No | — | — |
| `meta_language` | `VARCHAR(20)` | No | — | — |
| `status` | `VARCHAR(30)` | No | — | — |
| `media_id` | `VARCHAR(100)` | No | — | — |
| `checked_at` | `DATETIME` | Yes | — | — |
| `match_error` | `TEXT` | No | — | — |

Composite UNIQUE: `(campaign_key, language)`.

### users

Dashboard accounts, roles and password hashes.

| Column | SQL type | Nullable | Key / relationship | SQL default |
|---|---|---|---|---|
| `id` | `VARCHAR(36)` | No | PK | — |
| `email` | `VARCHAR(254)` | No | UNIQUE | — |
| `name` | `VARCHAR(100)` | No | — | — |
| `password_hash` | `TEXT` | No | — | — |
| `role` | `VARCHAR(20)` | No | — | — |
| `active` | `BOOLEAN` | No | — | — |
| `created_at` | `DATETIME` | No | — | — |

### webhook_events

Deduplicated signed Meta webhook payloads.

| Column | SQL type | Nullable | Key / relationship | SQL default |
|---|---|---|---|---|
| `id` | `VARCHAR(64)` | No | PK | — |
| `payload` | `JSON` | No | — | — |
| `created_at` | `DATETIME` | No | — | — |

## All foreign-key relationships

| Child field | Parent field | On delete |
|---|---|---|
| `audit.user_id` | `users.id` | `NO ACTION` |
| `campaigns.user_id` | `users.id` | `NO ACTION` |
| `campaigns.batch_id` | `imports.id` | `NO ACTION` |
| `conversations.assigned_to` | `users.id` | `NO ACTION` |
| `conversations.recipient_id` | `recipients.id` | `NO ACTION` |
| `conversations.campaign_id` | `campaigns.id` | `NO ACTION` |
| `conversations.customer_id` | `customers.id` | `NO ACTION` |
| `import_rows.customer_id` | `customers.id` | `NO ACTION` |
| `import_rows.batch_id` | `imports.id` | `NO ACTION` |
| `imports.user_id` | `users.id` | `NO ACTION` |
| `lead_notes.user_id` | `users.id` | `NO ACTION` |
| `lead_notes.lead_id` | `leads.id` | `NO ACTION` |
| `leads.assigned_to` | `users.id` | `NO ACTION` |
| `leads.campaign_id` | `campaigns.id` | `NO ACTION` |
| `leads.customer_id` | `customers.id` | `NO ACTION` |
| `leads.conversation_id` | `conversations.id` | `NO ACTION` |
| `login_sessions.user_id` | `users.id` | `NO ACTION` |
| `messages.recipient_id` | `recipients.id` | `NO ACTION` |
| `messages.customer_id` | `customers.id` | `NO ACTION` |
| `messages.conversation_id` | `conversations.id` | `NO ACTION` |
| `recipients.customer_id` | `customers.id` | `NO ACTION` |
| `recipients.campaign_id` | `campaigns.id` | `NO ACTION` |

## JSON fields and runtime flow structure

| Field | Stored structure |
|---|---|
| `settings.value` | `{"value": ...}` for ordinary settings; `{"encrypted": "Fernet ciphertext"}` for confidential settings |
| `imports.worksheets` | Worksheet name → detected column-header list |
| `imports.mapping` | `{worksheet, columns: {name, phone, language}}`; columns are zero-based indexes or null |
| `imports.summary` | `{total, valid, invalid, duplicates}` |
| `campaigns.snapshot` | Copy of flow catalogue + selected language bindings + `test_campaign` |
| `conversations.answers` / `leads.answers` | Captured responses keyed by workflow field |
| `conversations.flow_snapshot` | Campaign workflow snapshot with `source_campaign` |
| `messages.payload` | Outbound `{wire, options, image, footer, version}` or inbound message data |
| `webhook_events.payload` | Verified raw Meta callback JSON |
| `jobs.payload` | Job references such as `{message_id}`, `{recipient_id}`, `{event_id}`, `{batch_id}` |
| `audit.details` | Action-specific metadata |

`flows/runtime_flow_v1.json` has this shape. Placeholders describe types, not actual records:

```json
{
  "version": "string",
  "campaigns": {
    "campaign_key": {
      "key": "string",
      "title": "string",
      "start": "node_id",
      "scope": "string",
      "languages": {
        "en": {
          "template_name": "Meta template identifier",
          "meta_language": "en",
          "body": "string",
          "footer": "string",
          "media_path": "relative PNG path",
          "options": [
            {
              "label": "button label",
              "next": "node_id"
            }
          ]
        },
        "hi": "same opening structure"
      }
    }
  },
  "nodes": {
    "node_id": {
      "capture": "answer key, where applicable",
      "handover": "optional: chat or telephone",
      "opt_out": "optional boolean",
      "languages": {
        "en": {
          "kind": "Reply buttons / List / Text",
          "body": "string",
          "footer": "optional string",
          "list_button": "optional string",
          "options": [
            {
              "label": "option label",
              "next": "node_id"
            }
          ]
        },
        "hi": "same node content structure"
      }
    }
  },
  "product_start": {
    "product_key": "node_id"
  },
  "selection_products": {
    "selection_node_id": ["product_key", "another_product_key"]
  },
  "content_hash": "SHA-256 of the catalogue excluding content_hash"
}
```

`capture` stores an answer-field key (or an empty string). `handover` and `opt_out` occur only on applicable nodes. `selection_products` maps each product-selection node to an ordered list of product keys.

Campaign keys: `personal_loan`, `home_loan`, `business_loan`, `loan_against_property`, `education_loan`, `vehicle_loan`, `life_insurance`, `health_insurance`, `general_insurance`, `loans`, `insurance`, `loans_insurance`, `agent_partnership`.

Opening headers are supplied through `messages.payload.wire.template.components` as image parameters referencing `template_bindings.media_id`. Updating a Meta template sample image does not update this binding; campaign image upload must replace the stored media ID. Already-launched campaign snapshots retain their captured IDs.

## Excel upload contract

A `.xlsx` workbook uses these three mapped fields:

| Field | Requirement |
|---|---|
| `name` | Optional customer name |
| `phone` | Required valid phone number; preferably country code and number stored as text, such as `+91…` |
| `language` | `en` or `hi`; blank uses campaign default. English/Hindi aliases are accepted by import validation. |

Header row is row 1. Operators choose a worksheet and map its columns. The application validates phone numbers, rejects formulas in mapped fields, reports duplicates and invalid rows, and stores the uploaded file plus import records. Opt-outs and other audience exclusions are separate from workbook columns.

## HTTP endpoint inventory

URLs below are relative to the public origin. The authenticated dashboard API is under `/api`; its writes require CSRF protection. The webhook uses signature verification instead. Swagger/OpenAPI endpoints are disabled.

| Method | Path |
|---|---|
| GET | `/` |
| GET | `/health` |
| GET | `/brand/logo.png` |
| GET | `/media/{campaign_key}/{language}` |
| POST | `/api/auth/login` |
| GET | `/api/auth/me` |
| POST | `/api/auth/logout` |
| GET / POST | `/webhooks/monyfriend` |
| GET | `/api/catalogue` |
| GET | `/api/overview` |
| POST | `/api/imports` |
| GET | `/api/import-template.xlsx` |
| POST | `/api/test-lab` |
| GET | `/api/imports` |
| GET | `/api/imports/{batch_id}` |
| POST | `/api/imports/{batch_id}/validate` |
| POST | `/api/campaigns/preview` |
| POST | `/api/campaigns` |
| GET | `/api/campaigns` |
| POST | `/api/campaigns/{campaign_id}/{action}` |
| GET | `/api/customers` |
| POST | `/api/customers/{customer_id}/suppress` |
| GET | `/api/conversations` |
| GET | `/api/conversations/{conversation_id}` |
| POST | `/api/conversations/{conversation_id}/simulate` |
| POST | `/api/conversations/{conversation_id}/reply` |
| POST | `/api/conversations/{conversation_id}/close` |
| GET | `/api/leads` |
| PATCH | `/api/leads/{lead_id}` |
| GET | `/api/users` |
| POST | `/api/users` |
| GET | `/api/settings` |
| PUT | `/api/settings` |
| PUT | `/api/bindings/{binding_id}` |
| POST | `/api/templates/sync` |
| POST | `/api/bindings/{binding_id}/media` |
| GET | `/api/reports/leads.csv` |
| GET | `/api/reports/exclusions.csv` |
| GET | `/api/audit` |
| POST | `/api/phone-health/refresh` |
| GET | `/assets/*` (compiled React CSS/JavaScript) |

## Main relationships in use

A workbook creates an import batch and import rows. Valid rows reference customers. A campaign references one batch and creates one recipient per eligible customer. Each recipient leads to a conversation and outbound opening message. Customer replies advance conversation nodes; qualified conversations create a single lead, optionally assigned to a user. Webhooks and delivery events update message/recipient delivery states. Durable jobs drive imports, sending and webhook processing.

Changing source files requires rebuilding the Docker image and recreating this project’s API and worker. Database/import files persist independently through the data mount. Only `/opt/moneyfriend` and the explicitly listed Money Friend host integration files belong to this deployment; other VPS projects are outside this inventory.
