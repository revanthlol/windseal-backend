# Windseal Backend & Dashboard Completion Design

**Date:** 2026-12-26
**Repos:** `revanthlol/windseal-backend` & `workofcharan/windseal-frontend`

## 1. Intent & Scope
Complete all remaining non-schema backend work in `windseal-backend` (excluding Tally XML schema intake/live import and production VPS/S3 provisioning) and wire `windseal-frontend/windseal-dashboard` end-to-end against a booted local Frappe/ERPNext v16 Docker stack.

**In scope:**
- Deepen `Branch & Reporting`, `Automation Policy`, `Gateway DocSpec`, and `Next.js Proxy & Session` seams (Candidates 1–4).
- Add `Windseal Branch Staff`, branch metadata on `Warehouse`, and org/notification policy fields on `Windseal Sync Settings`.
- Add `auth`, `staff`, `settings`, branch-filtered list endpoints, and live overview/ageing/trend/report aggregations in `windseal_core.api.v1`.
- Complete scheduled automations (daily low-stock alerts, daily internal-only overdue invoice reminders, weekly executive digest) + 6 full n8n workflows (SMTP Email + Telegram + Slack adapters).
- Upgrade `infra/compose.local.yaml` to boot the full layered ERPNext v16 + MariaDB + Redis + n8n stack locally, seed demo data/users, and verify `windseal-tally-agent` via a mock Tally XML smoke test.
- Wire all 9 `windseal-dashboard` views through a Next.js BFF proxy with per-user login, dynamic branches, and Mirror-phase Tally-ownership read-only guards.
- Commit and push changes to each repo's respective GitHub account (`revanthlol` / `workofcharan`).

**Out of scope:**
- Real Tally company XML schema/export & live VPS/S3 deployment (`docs/whats-left.md` A, B, C, D).
- Deferred modules in `docs/domain-model.md` (Manufacturing BOMs, Tiered Pricing, Warranty Claims, Inter-Branch Transfers, Field Sales) and Go agent SQLite/WebSocket/write-back rewrites.

## 2. Approaches Considered
- **Approach A (Chosen):** Apply all 4 architecture deepening candidates upfront (`Branch & Reporting` module, `Automation Policy` + injectable n8n adapter, `Next.js Proxy & Session` BFF seam, declarative `DocSpec` in `utils/gateway.py`) before building new endpoints and wiring the frontend. Fixes the `service.py` double-increment bug and eliminates duplicated filter/auth logic across 15+ endpoints.
- **Approach B:** Keep `masters.py`/`transactions.py` shallow pass-through wrappers and add branch filters inline. Rejected due to repeated query/filter logic.

## 3. Key Architecture & Safety Invariants
- **Ownership safety:** `install.py` keeps `Customer`, `Supplier`, `Item`, `Sales Invoice`, `Purchase Invoice`, `Payment Entry`, and `Journal Entry` owned by `Tally` by default (`Mirror` phase). `auth.me` and `settings.get_settings` expose the ownership map so `windseal-dashboard` marks Tally-owned Add actions read-only unless `Windseal Admin` flips ownership (or demo seed is run with `--erp-writable` / dev toggle).
- **Internal-only overdue reminders:** Overdue invoice automations notify internal Windseal Accounts & Sales recipients/channels only, never external customers.
- **Browser secret isolation:** Raw Frappe API keys/secrets or session cookies never leak into client bundles; Next.js server Route Handlers proxy authenticated user sessions.
