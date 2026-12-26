# Windseal ERP + CRM Backend — Detailed List of What's Left

Last updated: **20 Dec 2026** (after full implementation audit & final code gap pass).

Everything that can be coded and tested **without** a live VPS, S3 bucket, or Windseal's Tally export is now implemented. **All it takes to run the API & database is booting the container + importing a Tally XML export.**

## Implementation status (code audit)

| Component | Status | Notes |
| --- | --- | --- |
| 10 Custom DocTypes + 113 Custom Fields + 6 RBAC roles + Desk Workspace | **Complete** | `apps/windseal_core` (includes `Windseal Branch Staff` & branch metadata) |
| Master APIs (`list`/`get`/`upsert` for Customer, Supplier, Item) | **Complete** | Declarative `DocQuerySpec` + branch filter + multi-field search |
| Transaction APIs (`list`/`get`/`create` for Sales Invoice, Purchase Invoice, Payment Entry, Journal Entry, Quotation, Sales Order) | **Complete** | Ownership guard + branch filter on every list/create |
| Auth, Staff, Settings & Reporting APIs (`auth.*`, `staff.*`, `settings.*`, `catalog.business_overview`) | **Complete** | Per-user login/RBAC, branch staff CRUD, ageing buckets, sales trend, branch breakdown |
| CRM APIs (`list`/`get`/`create`/`update_lead_status`) | **Complete** | Triggers n8n event webhook |
| Sync & Reconcile APIs (`dashboard`, `set_entity_ownership`, `list_sync_batches`, `list_sync_logs`, `retry_sync_log`, `list_mappings`, `upsert_mapping`, `list_reconcile_reports`, `get_reconcile_report`, `signoff_reconcile_report`) | **Complete** | Idempotency enforced on all writes |
| Tally Ingest APIs (`heartbeat`, `ingest_xml`, `ingest_batch`, `enqueue_backfill`, `reconcile_deletes`, `submit_reconcile_snapshot`, `pending_outbox`, `ack_outbox`) | **Complete** | Auto-computes ERP rows from MariaDB when omitted |
| Scheduled Automations & Operational Alerts (`send_low_stock_alerts`, `send_overdue_invoice_reminders`, `send_weekly_digest`, `emit_n8n_alert`) | **Complete** | Internal-staff overdue reminders + policy toggles + 6 multi-channel n8n workflows (`SMTP`, `Telegram`, `Slack`) |
| Chunked async XML backfill (`process_xml_backfill_chunk`) | **Complete** | Runs on `long` RQ worker so Gunicorn never times out |
| Go Tally Agent (`windseal-tally-agent.exe`) | **Complete** | Delta poll, master export, GUID delete diff (10m), crash-safe buffer, `-import-xml` one-shot uploader, NSSM Windows service script |
| Local Full-Stack Docker + Smoke Test (`compose.local.yaml`, `local-up.sh`, `smoke-test-local.sh`) | **Complete** | Boots ERPNext v16 + MariaDB + Redis + n8n, seeds demo data/users, imports n8n workflows, tests Go agent live |
| Next.js Dashboard Wiring (`windseal-dashboard`) | **Complete** | Server-side BFF proxy (`/api/auth/*`, `/api/erp/*`), dynamic branches, ownership-aware Add guards |

---

## Remaining items (ONLY external inputs, deployment, and optional enhancements)

### A. Inputs needed from Boss / Accountant (see [tally-intake-checklist.md](tally-intake-checklist.md))
- [ ] TallyPrime vs ERP 9 exact version, single PC vs Tally Server, Windows version.
- [ ] Exact Tally company name(s), multi-company flag, Financial Year start/end dates.
- [ ] Real record counts (if ~10x the 50k estimate, size VPS to 12–16 GB RAM / 60–80 GB disk).
- [ ] Sample Tally XML export (masters + sample Sales/Purchase/Receipt/Payment/Journal vouchers).
- [ ] Custom voucher types, custom UDF/TDL fields, and last GST voucher numbers per series.
- [ ] Confirmation on whether e-invoicing / e-way bill applies (and budget for India Compliance GST API account).
- [ ] Confirmation on whether ERPNext → Tally write-back is needed during parallel run (default: skip).
- [ ] Backup retention / RPO expectations and name of accountant who signs off `Windseal Reconcile Report`.

### B. VPS, S3 & Deployment (1–2 days once provisioned)
- [ ] Provision dedicated **4 vCPU / 8 GB RAM / 30+ GB SSD** VPS (the inspected `ebin` server is 2 vCPU / 5.8 GB RAM / 19 GB disk at 83% used with active apps — too small).
- [ ] Point DNS (`erp.<domain>`, `n8n.<domain>`) to the VPS.
- [ ] Create S3-compatible bucket + lifecycle rules (14d daily / 3m weekly / statutory monthly) + optional `rclone crypt` Drive cold copy.
- [ ] Run `./infra/scripts/harden-vps.sh`, fill `infra/.env`, run `./infra/scripts/build-image.sh windseal-erpnext:v16`, boot via `compose.override.yaml --scale queue-short=0`, run `bench new-site` with all 6 apps.
- [ ] Configure S3 keys in `erpnext_s3_integration` + `rclone` + cron jobs (`backup.sh`, `disk-alert.sh`, `weekly-prune.sh`) + external uptime monitor.
- [ ] Import the 3 n8n workflows (`infra/n8n/`) and attach Telegram/Slack/email notification nodes.
- [ ] Provision 2FA admin user + scoped API keys (`Windseal Tally Agent`, `Windseal n8n Automation`, frontend).
- [ ] Run `bench --site <site> execute windseal_core.demo.seed_demo_data` for frontend staging testing.
- [ ] First real `bench migrate` + `docker stats` memory verification + `backup.sh` verification.

### C. Tally Import, Live Sync & GST Setup (1.5–2.5 weeks once Tally export arrives)
- [ ] Run `frappe/tally_migrator` on a copy of real data for masters + opening balances (or upload XML with `windseal-tally-agent.exe -import-xml export.xml`).
- [ ] Populate `Windseal Tally Mapping` rules for Windseal's real accounts, tax templates, voucher types, UOMs, godowns, and UDFs.
- [ ] Install `windseal-tally-agent.exe` on the office Tally PC via `tally-agent/install-windows-service.ps1`.
- [ ] Configure GSTINs, tax templates, and voucher naming series continuing strictly after Tally's last numbers.
- [ ] Verify offline replay, 10-min delete reconciliation, tax/rounding drift handling, and run `retry_sync_log` on any failed test record.
- [ ] (Only if e-invoice required) Connect paid India Compliance GST API credentials.

### D. Frontend Integration & Cutover (parallel with C, then 2–4 days cutover)
- [ ] Share [api/openapi.yaml](api/openapi.yaml) and [frontend-quickstart.md](frontend-quickstart.md) with frontend developer; configure `allow_cors` in `site_config.json`.
- [ ] Measure list endpoint latency & MariaDB slow query log on real data; add indexes if p95 > 300 ms.
- [ ] Run `./infra/scripts/restore-test.sh` against a real S3 backup.
- [ ] Dry-run cutover on a temporary copy → accountant signs off final `Windseal Reconcile Report`.
- [ ] Production cutover: freeze Tally → final delta → flip `Windseal Entity Ownership` to `ERPNext` → set `sync_phase = Archive` → lock Tally company read-only.

### E. Optional / Deferred (only build if actually needed)
- [ ] ERPNext → Tally write-back XML importer inside Go agent (`pending_outbox` / `ack_outbox` server endpoints already exist).
- [ ] Switch Go agent from HTTPS polling/push to outbound WebSocket (only if VPS → PC push commands are needed).
- [ ] Upgrade Go agent buffer from crash-safe JSONL to SQLite (only if huge offline queues occur).
- [ ] Move n8n from SQLite to Postgres (only if SQLite locks; +~300 MB RAM).
- [ ] Email notification delivery (no email tool connected here; configure SMTP/Telegram inside ERPNext/n8n).
