# Windseal ERP + CRM Backend — Phased Execution Plan & Timeline

This plan prioritizes **reusing maintained open-source components** so engineering time goes only into Windseal's custom API contract, reconciliation loop, and company-specific mappings.

## Open-source components reused (no wheel reinvented)

| Need | Reused Open-Source Project | Notes |
| --- | --- | --- |
| ERP Core | `frappe/erpnext` (`version-16`) | Stock install, never forked |
| India GST / e-invoice / e-way bill | `resilient-tech/india-compliance` (`version-16`) | Paid API account needed only for live GST/e-invoice filing |
| CRM | `frappe/crm` | Links cleanly to ERPNext Customer, Quotation, Sales Order |
| S3 Attachments & Backups | `Solufy-ERPNext-Apps/erpnext_s3_integration` (`version-16`) | Direct S3 uploads, pre-signed URLs, backup sync (supports MinIO/AWS/R2) |
| Tally Masters & Opening Balances | `frappe/tally_migrator` | Official Frappe XML importer with trial balance reconcile & undo |
| Docker Packaging & Stack | `frappe/frappe_docker` (`images/layered/Containerfile`) | Standard `apps.json` BuildKit build |
| Workflow Automation | `n8n` (SQLite, pruned) | Orchestration/alerts only; no accounting logic |
| Reverse Proxy & TLS | `caddy:2-alpine` | Automatic HTTPS, only 80/443 exposed |

---

## Delivery phases & exit criteria

### Phase 0 — Base Repository & Contracts (Done — this commit)
- **Deliverables:**
  - Monorepo layout (`apps/windseal_core`, `tally-agent`, `infra`, `docs`)
  - 9 Frappe DocTypes + 78 custom sync fields across 9 ERPNext DocTypes
  - 6 RBAC roles (`Windseal Admin`, `Sales`, `Accounts`, `Auditor`, `Tally Agent`, `n8n Automation`)
  - Isolated `adapters/tally/` parser, pluggable DB-backed mapper, reconciliation engine
  - Versioned API (`/api/method/windseal_core.api.v1.*`) + OpenAPI 3.1 contract for frontend team
  - Go Tally sync agent (pure stdlib, sequential XML poller, crash-safe JSONL buffer, Windows static build)
  - Docker Compose configs (`compose.override.yaml` + `compose.local.yaml`), `Dockerfile`, `apps.json`, Caddy, MariaDB, Redis, n8n workflow, ops scripts
  - Standalone Python + Go unit tests
- **Exit criteria:** `make test`, `make validate`, and `make build-agent-windows` pass cleanly; pushed to GitHub.

### Phase 1 — Server Bring-Up & Image Build (1–2 days)
- **Deliverables:**
  - Harden VPS (`infra/scripts/harden-vps.sh`), install `daemon.json`, configure DNS (`erp.<domain>`, `n8n.<domain>`)
  - Run `infra/scripts/build-image.sh` to build ERPNext v16 + `india_compliance` + `crm` + `erpnext_s3_integration` + `tally_migrator` + `windseal_core`
  - Boot stack via `compose.override.yaml` (`--scale queue-short=0`), create site, install apps, run `bench migrate`
  - Configure S3 bucket credentials in `erpnext_s3_integration` + `rclone` nightly backup cron + external uptime monitor + disk alert webhook
- **Exit criteria:** `GET /api/method/windseal_core.api.v1.health.ping` returns `200 OK` over HTTPS; backup cron pushes test archive to S3; `docker stats` within 5.5 GB RAM budget.

### Phase 2 — Tally Schema Intake & Master Load (2–4 days, gated on business inputs)
- **Deliverables:**
  - Collect answers to [tally-intake-checklist.md](tally-intake-checklist.md) + sample Tally XML export (anonymized copy if needed)
  - Populate `Windseal Tally Mapping` rules for Windseal's real chart of accounts, GST templates, UOMs, godowns, and custom UDFs
  - Run `frappe/tally_migrator` on a copy of Tally data for masters, opening balances, and closing stock
- **Exit criteria:** Customers, Suppliers, Items, and Opening Balances match Tally Trial Balance.

### Phase 3 — Live Delta Sync & Reconciliation (4–6 days)
- **Deliverables:**
  - Deploy compiled `windseal-tally-agent.exe` on the office Tally PC as a Windows service (`nssm` or Task Scheduler)
  - Provision dedicated API key/secret with **only** `Windseal Tally Agent` role
  - Validate AlterID delta polling, delete reconciliation (GUID diff), offline buffer replay, and reconciliation reports
  - Tune tax/rounding handling on real invoices and get accountant sign-off on a test `Windseal Reconcile Report`
- **Exit criteria:** Fresh Tally vouchers appear in ERPNext within 10–30 s; zero uninvestigated variance on Trial Balance / Receivables / Payables / Stock.

### Phase 4 — Frontend Integration, CRM & n8n Workflows (1–2 weeks, parallel with Phase 3)
- **Deliverables:**
  - Frontend team integrates against [api/openapi.yaml](api/openapi.yaml) + Frappe REST resource API
  - Configure Frappe CRM pipelines & Lead → Quotation → Sales Order handoff
  - Activate n8n alert workflows (disk alert, sync failure alert, lead notification, invoice reminders)
  - Benchmark list endpoints with `docker stats` and MariaDB slow query log; adjust indexes if p95 > 300 ms
- **Exit criteria:** End-to-end user acceptance testing passed on staging/temp copy.

### Phase 5 — Dry-Run & Production Cutover (2–4 days)
- **Deliverables:**
  - Full dry-run cutover on a temporary copy (freeze → delta → reconcile → sign-off → voucher series continuity check)
  - Production cutover: lock Tally company as read-only archive, flip `Windseal Entity Ownership` rows from `Tally` to `ERPNext`, set `sync_phase = Archive`
  - Test full backup restore on a separate machine
- **Exit criteria:** Accountant signs off; ERPNext is system of record; Tally is read-only archive.

---

## Realistic Total Timeline

Assuming one backend developer working steadily (with the frontend developer working in parallel from Phase 1 onward):

| Scenario | Duration |
| --- | --- |
| **Base API + DB + Infra + Agent repo ready** | **Done today** |
| **Staging server live with real APIs for frontend team** | **1–2 days** |
| **Full Tally sync + reconciliation (once boss gives Tally access/export)** | **1.5–2.5 weeks** |
| **End-to-end go-live & cutover (including accountant review + UAT)** | **3–4 weeks total** |

*Main schedule risk:* waiting on Tally company access, chart of accounts, and accountant sign-off — technically nothing else blocks Phase 1 or frontend development. Adding the optional ERPNext → Tally write-back path would add roughly **1–2 extra weeks** and should stay disabled unless business strictly requires it during parallel run.
