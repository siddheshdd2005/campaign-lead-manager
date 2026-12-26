# Money Friend VPS deployment

Current production image, verified 3 December 2026: `moneyfriend-prod-app:customer-search-20261106T054448Z`. The active VPS source and runtime image match this checkout's application code, dependency locks, workflow catalogue and required assets. The source-tree documentation and build exclusions are synchronized with this checkout. Shared non-secret runtime settings and dashboard preferences match the VPS; local origins, database paths and credentials remain specific to the local environment.

The 27 November cleanup removed previous deployment bundles, old image tags and obsolete host frontend bundles. Historical rollout paths below document past changes and may no longer exist. The live application remains under `/opt/moneyfriend/app`, with production data and secrets in their separate directories. A verified current recovery archive is retained under `/opt/moneyfriend/backups/moneyfriend-current-recovery-20261127T091817Z.tar.gz`; daily backup rotation remains enabled.


Live dashboard: https://moneyfriend.13-140-170-213.sslip.io
Callback: https://moneyfriend.13-140-170-213.sslip.io/webhooks/monyfriend
VPS: 13.140.170.213. Project directory: `/opt/moneyfriend`.

Docker Compose project `moneyfriend-prod` has two unprivileged containers: API and exactly one durable worker. API publishes only `127.0.0.1:18001`, behind the new host Nginx virtual host named `moneyfriend`; no other project's virtual-host files or containers are managed by this deployment. Data is mounted at `/opt/moneyfriend/data`, secrets at `/opt/moneyfriend/secrets/app.env` (root-only). Both containers have restart policies, memory/CPU limits, a read-only image filesystem, bounded logs and health checks. SQLite WAL and one worker are retained; this is the tested single-server architecture and does not support horizontal scaling. The API uses one Uvicorn process. Meta credentials never enter the Docker image.

Existing users, contacts, histories, opt-outs, import files, campaign media bindings and encrypted settings are migrated. The same encryption key and dashboard credentials are retained. Stored workbook paths are rewritten for `/app/data/imports`. Old login sessions are invalidated. The verify token and Meta App Secret are unchanged. A WABA-specific callback override moves only account `28537487632555762`, leaving the Meta app's global callback unchanged.

Commands on the VPS (only this project):

```sh
sudo docker compose -f /opt/moneyfriend/app/deploy/compose.yaml ps
sudo docker compose -f /opt/moneyfriend/app/deploy/compose.yaml logs --tail 100 api worker
sudo docker compose -f /opt/moneyfriend/app/deploy/compose.yaml up -d --no-build
sudo docker compose -f /opt/moneyfriend/app/deploy/compose.yaml restart api worker
sudo systemctl start moneyfriend-backup.service
sudo systemctl status moneyfriend-backup.timer
```

Backups run at 02:00 Asia/Kolkata with seven snapshots retained in `/opt/moneyfriend/backups`. They include the consistent SQLite snapshot, imports and environment/encryption key. An initial post-migration backup is taken. Certificate renewal uses the existing Certbot timer and this certificate's webroot challenge. The new certificate is named `moneyfriend-vps`. Nginx reloads gracefully after renewal. The IP-based hostname depends on sslip.io DNS; a custom domain can be added later.

## Uploaded workbook retention

Successful validation saves the parsed contacts, import rows and summary, marks the import `ready`, and queues a `cleanup_import` job in the same database transaction. The worker deletes the original `.xlsx` only in a subsequent task, after that transaction commits. It then clears the stored file path. Dashboard import history, audience selection, campaign previews and sending use the retained database records.

Files still being inspected, awaiting mapping, being validated or in a failed import remain available. A filesystem cleanup error retries using the normal job retry policy without changing a successfully validated import to `failed`. A missing file is accepted on retry after an interruption. After three unsuccessful cleanup attempts, inspect the failed job and correct filesystem permissions before requeuing it. Only `.xlsx` paths directly inside this application's `data/imports` directory can be removed.

Backups include any originals still present when the snapshot is taken. Previously archived workbooks expire through the existing seven-backup rotation. This policy does not remove contacts, campaign history or opt-outs, and does not automatically expire failed or abandoned uploads.

Deployed on 12 October 2026 as `moneyfriend-prod-app:20261012-import-cleanup`. The rollout updated only the import/worker code using the previous production image as its base. All 680 local tests and 11 cleanup tests in an isolated VPS container passed. The live worker also completed cleanup for 20 existing validated imports while retaining all database audience and history records. Both Money Friend services were healthy afterward; all 16 unrelated containers, other listening ports and Nginx configuration matched the pre-deployment baseline. A backup and rollback source/configuration copies were retained, and the original sending-pause setting was restored. Rollout evidence is under `/opt/moneyfriend/deployment/import-cleanup-20261012`.

For a code update, upload source into this directory, then build only this Compose project and recreate its services. Do not run Docker prune, stop unrelated containers, replace global Nginx configuration or publish additional host ports. Preserve the secrets and data directories.

## Updating approved template wording

The application checks Meta's opening body, footer, image header and quick-reply labels/order against `flows/runtime_flow_v1.json`. An approved spelling correction still fails this check until the catalogue contains the same text. Template sync refreshes Meta approval and checks the match; it does not change the catalogue. In WhatsApp setup, each binding shows the specific mismatch. Template names remain the actual Meta identifiers, including `monyfriend_` if those names were retained.

Update only the intended body/footer fields with the exact approved text. Preserve the button IDs, order, transition targets and existing VPS media paths when updating wording alone. Recompute `content_hash` as SHA256 of `json.dumps(catalogue_without_content_hash, sort_keys=True, ensure_ascii=False).encode()` to invalidate old audience previews. Keep a copy of the current catalogue and image before deployment.

Upload the corrected catalogue to `/opt/moneyfriend/app/flows/runtime_flow_v1.json`, then run on the VPS:

```sh
sudo docker compose -f /opt/moneyfriend/app/deploy/compose.yaml build api
sudo docker compose -f /opt/moneyfriend/app/deploy/compose.yaml up -d --no-build api worker
sudo docker compose -f /opt/moneyfriend/app/deploy/compose.yaml ps
```

The file is included in the image and loaded at process startup, so editing the host file or restarting without rebuilding does not apply it. Both services use the rebuilt image. In the live dashboard, open WhatsApp setup, sync templates, check APPROVED with no mismatch, then create a fresh audience preview. Existing conversations retain their original flow snapshots. If a Meta template name changed, update that binding in WhatsApp setup before syncing; a content-only spelling correction does not require changing the name. Changes to media require transferring the new files, updating catalogue paths, rebuilding, and uploading campaign media to Meta separately.

On 7 October 2026, all 26 approved language versions were matched after the opening-body branding correction from Mony Friend to Money Friend. The VPS's existing media paths and conversation transitions were preserved.

## Updating campaign header images

The header sample saved in WhatsApp Manager is separate from the image used by an API send. This application's payload explicitly supplies the uploaded image ID stored on the campaign binding. Template sync checks an image header exists; it does not download or replace that image. Updating only the Meta sample therefore leaves the previously uploaded campaign media in use.

Deploy the final PNGs and update their `media_path` entries in the runtime catalogue. Recompute `content_hash`, rebuild the image, and recreate API and worker as above. During rollout, use the dashboard global pause to prevent launches with partially updated bindings. Open WhatsApp setup and use **Upload image** for each changed language binding, or the bulk upload action. Verify the preview image, sync template status, restore the previous pause state, and generate a fresh audience preview before launching a new campaign. Already launched campaigns retain the media IDs captured in their snapshots; delivered messages are not changed by a media update.

The current campaign artwork is the 26 PNGs in `assets/campaigns/moneyfriend-12x7-2026-10-07/English/` and `Hindi/`. Message bodies, buttons and approved template identifiers remain unchanged during this media-only update.

To restore, stop only this project's API and worker, privately extract the selected backup into `/opt/moneyfriend`, set data ownership to UID/GID 10001 and secrets mode 0600, then start these two services. Keep the encryption environment paired with its database. Before restoring an old outbox, review queued/sending messages to avoid replaying already submitted campaigns.

The local Money Friend API and worker are stopped after successful cutover so they cannot create divergent records or duplicate sends. The other local chatbot, ngrok gateway and all pre-existing VPS projects remain intact.


## Home Loan English utility opening — 26 October 2026

Only `home_loan/en` uses the Meta-approved `utility_demo` template (`en`, category `UTILITY`). Its exact body is:

> Hi Customer,
> Your MoneyFriend - Home Loan details are available to view.
> Click below to check.

The approved template has no header or footer. Its two quick replies map `Check Now` to `home.purpose` and `Stop` to `stop`. Home Loan Hindi and all other opening language versions retain the existing Marketing/image/three-button contract; every follow-up node is unchanged. This utility message should be used for an actual customer-specific Home Loan service update, matching its stated purpose.

The validator uses the category and header format declared in the reviewed opening definition, defaulting to Marketing and image for existing definitions. Sending builds the exact configured number of quick replies and omits the header only for a headerless definition. Media upload is not required for Home Loan English. The dashboard preview, simulator and template mapping reflect this. Template auto-refresh validates the immutable campaign category/header/content as well as current approval, and holds mismatched historical snapshots for review rather than rewriting them.

New campaigns require a fresh preview after this catalogue change. Existing campaign/conversation snapshots and received messages are not rewritten or resent.

Deployed image: `moneyfriend-prod-app:home-utility-20261026T062130Z`. Validation passed: 726 local tests and 726 isolated VPS-image tests, plus a fresh read of Meta approval and the live application readiness check. Both Money Friend services are healthy. The other 25 bindings, all 21 unrelated containers, all listening ports and Nginx hashes were unchanged. No real customer messages were sent during verification. Deployment backup/source copies and verification evidence: `/opt/moneyfriend/deployment/home-loan-en-utility-20261026T062130Z`.


## Retry eligibility after failed openings — 27 October 2026

A confirmed failed opening no longer counts as an active conversation for campaign exclusion when it has no customer response, assigned executive, lead, follow-up activity, delivery/read evidence or human handover. This also covers existing failed records automatically; no history is deleted, conversations are not forcibly closed, and no failed recipients/jobs are requeued. Keeping the original record allows delayed customer replies to follow their original flow. Queued, submitted, sent and uncertain messages stay protected from duplicate sends. Opt-outs, invalid rows and duplicate phone rows remain excluded.

If a recent campaign timestamp came from a failed submission, cooldown checks reconcile it against other live template messages. Earlier successful or unresolved submissions retain their own cooldown; the failure does not restart the clock. Future accepted submissions record their timestamp in the message payload for precise reconciliation. Legacy messages use the earliest delivery-status evidence, falling back conservatively to message timestamps. Stored contact timestamps remain intact as history.

This change applies to audience preview and the worker's checks before preparing/sending an opening. Existing template definitions, Home Loan English `utility_demo`, callback configuration, import schema and all follow-up flows are unchanged. Run a fresh audience preview before retrying; importing the same workbook again is not necessary when the validated import is already present.

Deployed as `moneyfriend-prod-app:failed-audience-20261027T045947Z`. All 754 tests passed locally and in an isolated VPS-image container. The saved 24 October 1,001-row audience now has 946 eligible and 55 excluded: 42 active/pending, 11 duplicates, one opt-out and one invalid number. All 933 confirmed failed contacts from that campaign are eligible. Template status was refreshed, history counts were unchanged and no real messages were sent. All 21 unrelated containers, listening ports and Nginx hashes were unchanged. Deployment evidence and source/configuration rollback copies: `/opt/moneyfriend/deployment/failed-audience-20261027T045947Z`.


## Contacts dashboard page hidden — 27 October 2026

Contacts is removed from the dashboard navigation and registered pages. Existing `#customers` links redirect to Overview on initial load and hash navigation. The aggregate Contacts count on Overview remains informational. Customer records, backend customer endpoints, phone deduplication, opt-outs, delivery/conversation eligibility, language settings and history are unchanged. Refresh an already-open dashboard to load the new bundle.

Deployed as `moneyfriend-prod-app:hide-contacts-20261027T055252Z`. Production build passed; the unused Contacts screen was removed from the compiled bundle. A live browser check confirmed `#customers` redirects to `#overview`. Both Money Friend services are healthy; all 26 template bindings, all 21 unrelated containers, ports and Nginx configuration are unchanged. No messages were sent. Deployment/source/configuration rollback evidence: `/opt/moneyfriend/deployment/hide-contacts-20261027T055252Z`.


## Responded-only live inbox — 27 October 2026

Inbox eligibility is based on persisted inbound messages, not a campaign opening, delivery receipt, conversation state, lead creation or handover alone. A conversation appears after any non-STOP customer text, reply button, list reply, media or other customer message. Empty text and system/status notifications do not qualify. STOP-only conversations remain hidden; an earlier qualifying reply keeps history visible if the customer later stops, with opt-out and reply restrictions preserved. Qualification uses each conversation's frozen button transitions as well as the existing English/Hindi opt-out vocabulary.

Inbound payload metadata stores `inbox_qualifying` and `client_activity_at`. The ORM classifies new and changed inbound messages, and initialization backfills existing or unannotated historical messages idempotently. Eligibility is evaluated from current message records, so deleting or correcting the last qualifying response can hide a thread without deleting its remaining history. Lists are ordered by latest customer activity and retain executive assignment restrictions. The list query filters before selecting records and projects only list fields, without a 100-conversation cap or loading large frozen snapshots.

Initialization adds one index (`ix_messages_inbox_activity`) and nine change-notification triggers to the Money Friend SQLite database. Message, conversation, customer and user changes update an opaque revision in `settings` within the same transaction. `/api/inbox/events` is an authenticated Server-Sent Events stream that publishes only revision notifications, rechecks session validity, sends keepalives and disables proxy buffering through its response header. No Nginx change or additional service/port is required. Stream updates are detected within approximately one second after commit; the dashboard coalesces refreshes, reconnects automatically and falls back to periodic refresh when disconnected.

Unanswered simulations are previewed inside Flow Test Lab rather than opening a draft in Inbox. The same qualification filter applies to simulated conversations in the inbox. No contact data, original message text, campaign snapshots or opt-outs are deleted during backfill. The metadata/index/triggers are compatible with a code rollback; initialization also repairs unannotated inbound rows received during a rollback interval.

Deployed as `moneyfriend-prod-app:live-inbox-20261027T065411Z`. All 813 tests passed locally and in the isolated VPS container. Existing inbound messages were backfilled (164 processed, 98 qualifying messages), producing 38 eligible threads: 35 live and three simulations. All inbound records are annotated. Public HTTPS event-stream delivery was verified at 0.936 seconds; core history counts were unchanged and zero real messages were sent during verification. All 26 bindings, all 21 unrelated containers, ports and Nginx configuration were unchanged. Evidence and rollback source/configuration copies: `/opt/moneyfriend/deployment/live-inbox-20261027T065411Z`.

### Import name exclusions — 28 October 2026

Newly validated worksheets require a non-empty text name (1–200 characters, containing a letter). All occurrences of a repeated normalized name are excluded, including the first occurrence. Comparison uses Unicode NFKC, case folding and collapsed whitespace within the selected worksheet. It does not compare names against historical uploads. Validation completes the whole worksheet before creating/updating eligible customers, so late repeats cannot leak into the campaign. Invalid rows cannot create customers or fill an existing blank name.

Exceptions use the existing `import_rows.reason` and campaign audience exclusion path, including CSV export and the existing acceptance checkbox for eligible recipients only. The campaign review now displays phone numbers separately and can reveal more than the first 100 excluded rows. No schema migration or historical revalidation is performed. Workbook cleanup still runs only after the validated database transaction commits.

Deployment evidence: `/opt/moneyfriend/deployment/import-names-20261028T053111Z`. Image: `moneyfriend-prod-app:import-names-20261028T053111Z`. Rollback sources and Compose are saved in that directory. Validation passed 665 focused local tests and all 840 tests in an isolated VPS image. The deployment checks historical import rows and customer-name fingerprints, template bindings, unrelated containers, Nginx configuration and listening ports.

### Separate Utility Home Loan campaign — 28 October 2026

`home_loan/en` is restored to `monyfriend_home_loan_intro_v1`: approved Marketing opening, the original current-branding image, footer, Interested / Stop / More details buttons. Its Hindi opening is unchanged.

`utility_home_loan/en` is a separate **Utility Home Loan** campaign using the already approved `utility_demo`: no image header/footer, Check Now / Stop buttons. It has no Hindi opening. Hindi-tagged recipients are listed among audience exclusions; the dashboard offers only supported opening languages. Customers can still switch the shared follow-up questions to Hindi after the opening.

Both campaigns enter `home.purpose` and create leads with product `home_loan`. No follow-up nodes, historic campaign snapshots, conversation snapshots, contact data, import validation rules or cooldown rules are rewritten. There are now 14 campaigns and 27 opening-language bindings.

Deployment: `/opt/moneyfriend/deployment/split-home-20261028T073922Z-r3`; image `moneyfriend-prod-app:split-home-20261028T073922Z`. The one-time mapping module is `backend/app/home_campaign_migration.py`; it validates both approved Meta contracts before changing either mapping, uses the verified original marketing media ID, and is idempotent. It is not a startup migration. Rollback restores the previous image/sources and only the two affected bindings; it never restores a whole database or rewinds outbound jobs. Historic snapshot/name fingerprints and unrelated bindings, containers, proxy configuration and ports are checked.

Verification: all 867 local tests passed (including the 2,000-recipient test); 79 focused tests passed in the isolated VPS image after the broader regression checks. Both live English template mappings are approved and ready; the public dashboard bundle matches the local build. All 25 unrelated bindings, 21 unrelated containers, listening ports, proxy configuration and historical snapshot/name fingerprints remained unchanged.

### Six Utility campaigns — 29 October 2026

The campaign list starts with six English Utility options: Home Loan, Personal Loan, Health Insurance, Life Insurance, Insurance Options and Loan Options. Their Meta names are respectively `utility_home_loan`, `utility_personal_loan`, `utility_health_insurance`, `utility_life_insurance_v2`, `utility_insurance_options_v2` and `utility_loan_options_v1`. All six use their exact approved body, no header/media/footer and Check Now / Stop quick replies. Check Now enters the existing corresponding product/menu start node. Follow-up nodes and the 13 existing marketing definitions are unchanged.

Utility Home Loan retains its campaign key and binding ID; only the new-opening mapping replaces `utility_demo`. Historical campaign and conversation snapshots remain frozen. New utility campaigns share their original product identity and safety checks. All six English-only openings exclude Hindi recipients through the existing language availability check; subsequent shared nodes still support English and Hindi. No Meta templates are deleted by this deployment.

Deployment evidence and rollback sources: `/opt/moneyfriend/deployment/six-utilities-20261029T061850Z`. The mapping migration validates all six Meta contracts before writing and can be run idempotently. Rollback restores only these template mappings and application sources/image, never the full database or outbound history.

### Utility Business Loan — 3 November 2026

`utility_business_loan` is a separate English Utility campaign mapped to Meta's approved `utility_business_loan_v2`. Its exact approved opening has no header or footer and uses Check Now / Stop quick replies. Check Now enters the existing `business.purpose` node; the product identity is `business_loan`. Existing campaign definitions and shared follow-up nodes are unchanged. The campaign appears in the leading utility group with a plain briefcase graphic used only on the dashboard.

Deployment evidence and scoped mapping rollback: `/opt/moneyfriend/deployment/business-utility-20261103T133230Z`. The utility mapping migration now accepts `--campaign` to validate and update only the selected campaign. This rollout adds one mapping and preserves all 32 existing mappings, customer/import records and historical campaign/conversation snapshots. It sends no real test messages.

### Utility Real Estate Agent Partnership — 4 November 2026

Adds `utility_agent_partnership` among the utility cards, mapped to Meta `utility_real_estate_partnership` (English). It copies the existing partnership flow metadata, product identity, request capture, STOP node and all three opening button destinations. Only the opening body/footer/template name differ; all shared follow-up nodes and existing campaign definitions are preserved. The dashboard uses a plain partnership icon; the template has no media header.

The template was Pending when discovered. The mapping migration can explicitly store a verified Pending mapping without granting sending approval; existing preview/send approval checks remain enforced. After Meta approves it, refresh templates in WhatsApp setup. Deployment evidence: `/opt/moneyfriend/deployment/partnership-utility-20261104T072028Z`. Rollback deletes only the newly added binding and restores the prior sources/image; historical records are not rewound.

Meta approved the partnership template during preparation; the deployed binding is APPROVED and passes live readiness. Validation: 1,033 local tests and 99 isolated VPS regression tests; no test messages were sent.
