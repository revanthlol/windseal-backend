# Windseal ERP + CRM: Final Architecture and Tech Stack

ERPNext v16 and n8n run on one 4 vCPU / 8 GB RAM / 30 GB VPS. A sync agent on the Tally PC feeds ERPNext over an outbound connection, and attachments and backups live on S3. Final, 19 Dec 2026.

## 1. Goals and constraints

The full stack fits on one 8 GB VPS with about 2.5 GB of RAM to spare, provided every container has a memory limit and the disk is kept lean.

- Tally stays the accounting source of truth for a few days after go-live. Then ERPNext becomes the books and Tally becomes a read-only archive.
- Tally data must reach ERPNext with low latency during that window (10-30 seconds is the realistic floor, set by Tally’s polling API).
- Data volume is estimated at about 50k combined records (customers, products, invoices and the ledger rows they generate). That is roughly 1 GB in MariaDB, and about 3 GB if invoices dominate.
- Server: one VPS used only for this business. 4 vCPU, 8 GB RAM, 30 GB SSD. It runs ERPNext and n8n. There is no separate staging, monitoring or analytics server.
- Open source only. The frontend is a separate project and is not hosted on this VPS.
- Attachments and backups go to S3. The 15 TB Drive pool is cold storage only.
- The Tally PC is on the office LAN, so nothing on it is exposed. Its agent connects out to the VPS.

## 2. Stack at a glance

| Layer | Choice | Note |
| --- | --- | --- |
| ERP core | ERPNext v16 (Frappe) | Stock install, never forked |
| India tax | India Compliance app | GST returns, e-invoice, e-way bill. GST API features need a paid account |
| CRM | Frappe CRM | Separate app, links to Customer, Quotation, Sales Order |
| Custom code | `windseal_core` Frappe app | Custom fields, versioned API, Tally adapter |
| Database | MariaDB, buffer pool 1 GB | Binary logging off |
| Cache and queue | Two small instances: cache (192 MB cap) and queue (no eviction) | Queued jobs are never evicted |
| API | Frappe REST plus versioned whitelisted methods | Gunicorn, 2 workers |
| Background jobs | One RQ worker on all queues, plus the scheduler | Imports and sync batches run here |
| Realtime | Frappe socket.io | Live sync status in the UI |
| Reverse proxy | Caddy | Automatic TLS, only 80 and 443 public |
| Automation | n8n on SQLite, execution history pruned | Orchestration only, no accounting logic |
| Tally bridge | Go agent on the Tally PC | Outbound WebSocket, local SQLite buffer |
| Files and backups | S3 | Drive via rclone as a cold copy |
| Deploy | Docker Compose via frappe\_docker | `mem_limit` on every service |
| Monitoring | External uptime monitor plus a disk alert | No Prometheus or Grafana |
| Frontend | Separate project, hosted elsewhere | Calls the API over HTTPS |

## 3. System overview

One VPS holds everything server-side. The Tally PC connects in over HTTPS, and S3 is the only external storage.

```
 Windseal office                          Internet
+-----------------------+                    |
| Tally PC              |                    |
|  Tally (XML, :9000)   |                    |
|  Sync agent (Go)      |--- outbound WSS ---+
+-----------------------+                    |
                                             v
+--------- VPS: 4 vCPU / 8 GB / 30 GB, Docker Compose ----------+
|                                                               |
|  Caddy :443                                                   |
|    erp.<domain>  --> Frappe backend (Gunicorn x2) + socket.io |
|    n8n.<domain>  --> n8n (SQLite)                             |
|                                                               |
|  Frappe backend <--> MariaDB (1 GB buffer pool)               |
|  RQ worker x1 + scheduler <--> Redis (x2)                     |
|  n8n --REST / webhooks--> Frappe (internal Docker network)    |
+------------------------------+--------------------------------+
                               | nightly backup, attachments
                               v
                       S3 bucket --rclone crypt--> Drive (cold)

 Frontend (separate host) --HTTPS--> erp.<domain>
```

Only Caddy listens publicly. Frappe, MariaDB, Redis and n8n talk over the internal Docker network, so n8n’s calls to ERPNext never leave the box.

## 4. Resource budget

The stack needs about 5.5 GB of the 8 GB RAM and 14-17 GB of the 30 GB disk, assuming the roughly 1 GB database. These are sizing estimates, not benchmarks. Check them with `docker stats` once real data is loaded.

| Component | RAM limit | CPU (typical) | Local disk |
| --- | --- | --- | --- |
| MariaDB (buffer pool 1 GB) | 1.5 GB | 1-2 cores, spikes on imports and reports | 1-3 GB |
| Gunicorn (2 workers) | 0.6 GB | 1-2 cores under load | none |
| RQ worker (1, all queues) | 0.5 GB | bursty (sync, imports) | none |
| Scheduler | 0.25 GB | negligible | none |
| socket.io | 0.2 GB | negligible | none |
| Redis (cache 192 MB cap + queue) | 0.3 GB | negligible | small |
| n8n (SQLite, pruned) | 1.2 GB | under 0.3 core | 1-2 GB |
| Caddy | 0.1 GB | negligible | none |
| OS + Docker (images, capped logs) | 0.8 GB | negligible | about 11 GB |
| **Total** | **about 5.5 GB** | **4 vCPU** | **about 14-17 GB of 30** |

The remaining 2.5 GB of RAM is not idle. Linux uses it as page cache for MariaDB, and it absorbs import spikes. The 13-16 GB of free disk is MariaDB scratch space for big sorts and `bench migrate`.

A 2 GB swapfile with `vm.swappiness=10` is an emergency buffer only. If the box swaps in normal operation, it needs more RAM.

## 5. Components and configuration

Every component runs stock, with limits set for this box. Settings below are copyable.

### ERPNext and `windseal_core`

- Pin Frappe, ERPNext, India Compliance and Frappe CRM to matching v16 releases. Test every upgrade on a laptop copy first.
- `windseal_core` is the only custom code. It holds the Tally fields (`tally_guid`, `tally_source`, `tally_alter_id`, `sync_state`) on synced doctypes, custom DocTypes, the versioned API, the Tally adapter, n8n webhook hooks, roles and tests.
- Nothing outside `adapters/tally/` knows Tally exists, so removing the bridge after cutover is a non-event.
- API tiers, in order of preference: the REST resource API for plain lists and CRUD (always paginated), then versioned methods under `/api/method/windseal_core.api.v1.*` for anything composed. There is no extra backend service.
- Auth is token-based, one key and secret per integration (n8n, Tally agent). Every write carries an idempotency key.

### MariaDB

Add these lines to the config that frappe\_docker ships. Keep its utf8mb4 settings and do not replace the file.

```ini
[mysqld]
innodb_buffer_pool_size = 1G
innodb_log_file_size = 256M
max_connections = 50
skip-log-bin
```

`skip-log-bin` stops binary logs from filling a 30 GB disk. The tradeoff is no point-in-time recovery: a restore returns to the last nightly backup.

### Redis

Two instances, because one shared instance with eviction on could drop queued jobs under memory pressure.

```
# redis-cache
maxmemory 192mb
maxmemory-policy allkeys-lru

# redis-queue
maxmemory-policy noeviction
```

### Frappe processes

- Gunicorn runs 2 workers. A worker takes about 150-300 MB and uses at most one core, so more than 4 cannot help on 4 vCPU.
- One RQ worker listens to all queues. A long import blocks short jobs until it finishes, so run bulk loads at night.
- The scheduler and socket.io each run as one small process.
- Service names and the place the worker count is set depend on the frappe\_docker version. Check the compose file you deploy.

### n8n

Orchestration only: lead alerts, invoice reminders, report emails, file moves. Accounting logic and the Tally sync stay in code.

```
EXECUTIONS_DATA_PRUNE=true
EXECUTIONS_DATA_MAX_AGE=72
EXECUTIONS_DATA_SAVE_ON_SUCCESS=none
N8N_DEFAULT_BINARY_DATA_MODE=filesystem
```

- SQLite is fine for a few dozen light workflows. If it starts locking, move n8n to Postgres, which adds about 300 MB.
- During a big Tally import, `docker stop n8n` frees about 1.2 GB if memory gets tight.
- ERPNext to n8n uses the Webhook doctype. n8n to ERPNext uses REST with its own API key and minimal roles.
- n8n is source-available (Sustainable Use License), which is fine for internal use.

### Caddy

Automatic TLS for two hostnames. Put n8n behind basic auth or an IP allowlist, since it can run arbitrary workflows.

```
erp.<domain> {
    reverse_proxy frontend:8080
}
n8n.<domain> {
    reverse_proxy n8n:5678
}
```

The upstream names must match your compose services. If the public hostname differs from the Frappe site name, set the site name header in the frappe\_docker config.

## 6. Tally bridge

A small agent on the Tally PC polls Tally and pushes changes to ERPNext over an outbound WebSocket. Tally owns each record until that module is cut over.

- Tally exposes only XML over HTTP (default port 9000). It has no webhooks and no change stream.
- It handles one heavy request at a time and can block on a UI dialog, so the agent never sends parallel requests.
- The PC is on the office LAN, so the agent connects out. Nothing is exposed.

### Phases

1. Mirror: Tally owns the data and ERPNext is a read-only shadow.
2. Parallel: modules flip to ERPNext one at a time (masters, sales, purchases, payments). An ownership flag per entity type (`owner = tally | erp`) is enforced in the API, not by convention.
3. Cutover: freeze Tally entry, run a final delta, flip the flags, lock the Tally company.
4. After: Tally is a read-only archive.

### Agent

- Go, single static binary, runs as a Windows service. Rust would also work, but the job is I/O and XML, so Go ships faster.
- One persistent outbound WebSocket with backoff reconnects and a 15-second heartbeat. It reports “Tally offline”, “company not loaded” or “dialog open” to the UI.
- A local SQLite buffer holds deltas during VPS downtime and replays them in order.

### Tally to ERPNext (read path)

- Poll the company-level AlterID every 10-30 seconds. When it moves, request only records with a higher AlterID, per voucher type, through a TDL collection request.
- Upsert on the Tally GUID, never on voucher number or name, since both are editable. Every write is idempotent.
- Deletes do not move AlterID. Every few minutes, compare GUID lists and counts per voucher type and soft-delete what vanished.
- Initial load: chunk by voucher type and date range, in batches of a few hundred records, so the single RQ worker is never blocked for long.
- Try an existing Tally migration app for masters and opening balances on a copy of their data. Write our own voucher importer.

### ERPNext to Tally (write path)

Skip it unless the parallel period needs ERP-created documents to appear in Tally. If it is needed:

- An outbox table holds the intent, and the agent sends an Import Data XML voucher and retries with backoff.
- Success means the voucher comes back through the read path with its GUID, not that the HTTP call returned 200.
- Pre-assign a reference we control so retries cannot create duplicates, and dry-run every import before it touches live books.

### Fidelity

ERPNext recomputes taxes and posts its own GL entries on submit, so a mirrored invoice can differ from Tally by rounding or tax treatment.

- After each sync batch, reconcile trial balance, receivables, payables and stock by item against Tally.
- Store the original Tally totals on the synced document so mismatches are queryable.
- Bring old history in as opening balances or Journal Entries, not as recreated invoices.

## 7. Storage, backups and recovery

Local disk holds only what must be local: the database, images and logs. Anything that grows unpredictably goes to S3.

| Item | Where | Why |
| --- | --- | --- |
| MariaDB, Redis, OS, images | Local SSD | Never a network or rclone mount |
| n8n data | Local, pruned | Small |
| Attachments (invoice PDFs, scans) | S3 through a Frappe S3 file-storage app | Grows forever. Confirm the app is maintained for v16 first |
| Nightly DB and file backups | Local for 2 days, then S3 | A dump is roughly a quarter of the DB size |
| Old Tally backups, archives | S3 or Drive (cold) | Rarely read |
| Drive pool (about 15 TB) | `rclone copy` with `crypt`, never mounted | Secondary backup copy only |

The database cannot live on S3. InnoDB depends on real `fsync` and POSIX semantics, so an S3 mount is slow at best and corrupting at worst.

Drive limits: API quotas and the roughly 750 GB/day upload cap throttle bulk moves, and pooled consumer storage depends on Google’s terms. It is never the only copy of their books.

### Nightly backup

Run from cron at 02:00. With Docker, `bench` runs inside the backend container, so prefix it with `docker compose exec backend`. Paths depend on your volume layout.

```bash
bench --site yoursite backup --with-files
rclone copy ~/frappe-bench/sites/yoursite/private/backups s3:yourbucket/backups
find ~/frappe-bench/sites/yoursite/private/backups -mtime +2 -delete
```

### Retention and recovery

- S3 lifecycle rules: daily backups for 14 days, weekly for 3 months, monthly for the statutory retention period.
- Recovery point is 24 hours because binary logs are off. The database is about 1 GB, so back up twice a day if their data changes quickly.
- Test a full restore on a laptop before go-live and every quarter after.
- Add provider-level VPS snapshots as a second layer.
- Keep the full Tally company data as a read-only archive indefinitely.

## 8. Deployment and operations

Everything runs from one Docker Compose project based on frappe\_docker. Each service gets a `mem_limit` that matches the budget in section 4, so a runaway container is killed on its own instead of taking MariaDB down.

### Compose limits

```yaml
# compose.override.yaml - service names follow frappe_docker's compose.yaml
services:
  db:           { mem_limit: 1536m }
  backend:      { mem_limit: 640m }
  queue-long:   { mem_limit: 512m }
  scheduler:    { mem_limit: 256m }
  websocket:    { mem_limit: 200m }
  redis-cache:  { mem_limit: 224m }
  redis-queue:  { mem_limit: 96m }
  n8n:          { mem_limit: 1280m, cpus: "0.5" }
  caddy:        { mem_limit: 128m }
```

frappe\_docker ships separate short and long queue workers. Run only the long one, which also listens to the short and default queues (verify its command in your version): `docker compose up -d --scale queue-short=0`. The `cpus` cap on n8n keeps a runaway workflow from starving ERPNext of CPU.

Cap container logs, which are the usual silent disk-filler. In `/etc/docker/daemon.json`, then `sudo systemctl restart docker`:

```json
{ "log-driver": "json-file", "log-opts": { "max-size": "10m", "max-file": "3" } }
```

### Security

- Non-root sudo user, SSH key-only, root login disabled, `fail2ban`, unattended security updates.
- Only 80 and 443 are public. Docker-published ports bypass `ufw`, so publish nothing except Caddy’s ports. MariaDB, Redis and n8n stay on the internal network.
- Secrets live in env files outside git.
- Frappe roles: sales, accounts, admin and a read-only auditor. 2FA for admins.
- One API key per integration. The Tally agent’s key can reach only the ingest endpoints.
- n8n sits behind basic auth or an IP allowlist.

```bash
sudo ufw default deny incoming
sudo ufw allow 22/tcp && sudo ufw allow 80/tcp && sudo ufw allow 443/tcp
sudo ufw enable
```

### Monitoring and routine

- An external free uptime monitor checks `erp.<domain>` and `n8n.<domain>`. It still alerts if the whole VPS dies, which an on-box monitor cannot do.
- A sync dashboard inside `windseal_core` shows last AlterID seen, lag, failed records and the last reconcile result.
- Disk alert at 70% (21 GB): a cron job runs `df --output=pcent / | tail -1` and posts to an n8n webhook that messages Telegram or Slack.
- Weekly: `docker image prune -af --filter "until=168h"` and a look at the MariaDB slow query log.

### Environments and delivery

- Dev and staging run on a laptop with frappe\_docker. Production is the only server environment. Do dry-run cutovers on a temporary copy that you shut down afterwards.
- Three repos: `windseal_core`, the Tally agent, and infra (compose files, Caddyfile, backup scripts). n8n workflows are exported to git.
- CI runs lint and tests and builds an image. Deploy by pulling a tagged image, then `bench migrate` as a deliberate step.
- Never change production DocTypes in the UI without exporting the fixture back to git.

## 9. Performance and upgrade triggers

Expect normal use to feel fast and bulk jobs to be slow. The first full Tally import is the stress test. None of this is benchmarked yet, so set real targets (for example p95 under 300 ms on list endpoints) after measuring on their data.

- The roughly 1 GB database fits the 1 GB buffer pool for its hot tables (GL, stock ledger, invoices), so queries mostly avoid disk.
- Always paginate. Use `frappe.get_all` or raw SQL for lists, never a `get_doc` loop.
- Run bulk work in the RQ worker, chunked and idempotent. Cache expensive reads in Redis with explicit invalidation.
- Index the fields the UI filters and sorts on.
- Tally to ERPNext freshness is 10-30 seconds, bounded by Tally’s API. ERPNext to Tally, if built, is 1-3 seconds while Tally is open and idle.

| Signal | Action |
| --- | --- |
| RAM above 85% in `docker stats` for a week, or any swap use | Resize to 12-16 GB and raise the MariaDB buffer pool |
| Disk above 70% | Grow the disk, check log caps and backup rotation |
| UI sluggish during imports | Run imports at night first. Add a second RQ worker only after adding RAM |
| n8n locks on SQLite | Move n8n to Postgres (about +300 MB) |
| Dashboards or reports slow | Read replica or analytics store, decided after measuring |
| Real data is about 10x the 50k estimate | 12-16 GB RAM and 60-80 GB disk |

## 10. Cutover plan and risks

Cutover is a staged ownership flip, rehearsed once on a copy before it is done for real.

1. Import masters, opening balances, outstanding bills and closing stock. Add the current and previous financial year vouchers only if needed for reporting.
2. On a copy of their data, reconcile trial balance, receivables, payables and stock by item. Their accountant signs off.
3. Dry-run the whole cutover once on a temporary copy of the stack.
4. Continue voucher number series from Tally’s last numbers with no gaps. GST is strict about this.
5. On the day: freeze Tally entry, run the final delta, flip the ownership flags, and lock the Tally company so nobody “fixes one thing” there.
6. Keep Tally read-only and archived.

| Risk | Mitigation |
| --- | --- |
| RAM exhaustion kills MariaDB | `mem_limit` on every service, no reliance on swap, imports at night, `docker stop n8n` during bulk loads |
| Disk fills on 30 GB | Log caps, binary logging off, backup rotation, alert at 70% |
| Single VPS is a single point of failure | Nightly S3 backups, provider snapshots, a tested restore. Recovery takes hours, not minutes |
| n8n workflow starves ERPNext | Memory and CPU caps, orchestration only, workflows in git |
| Tally closed or blocked by a dialog | Agent heartbeat, local buffer and replay, “Tally offline” status in the UI |
| AlterID misses deletes | Periodic GUID reconcile |
| Multi-company or financial-year rollover | Handle company and year explicitly in the agent config |
| Tax or rounding drift against Tally | Reconcile after every batch, store original totals |
| Drive pool is unreliable | Cold copy only |
| One developer on a large scope | Skip the write path unless required, use stock ERPNext |

## 11. Build order and open questions

Build the infrastructure and the reconcile loop before any feature work, because the sync and the reconciliation are what the accountant has to trust.

1. VPS: harden, install Docker, Caddy, log caps, S3 backups, external monitor.
2. Laptop: ERPNext v16 with India Compliance and Frappe CRM in frappe\_docker. Load a copy of Tally masters and evaluate the migration apps.
3. `windseal_core` skeleton: custom fields, API v1 conventions, auth, an OpenAPI document for the frontend team.
4. Tally agent and ingest endpoints: masters first, then vouchers, then the reconcile job and sync dashboard.
5. Reconciliation reports and the accountant review loop.
6. CRM flows and n8n automations.
7. Measure on real data with `docker stats` and the slow query log. Adjust limits.
8. Dry-run cutover, then production cutover.

Open questions:

- Real voucher and stock item counts. The 50k figure is an estimate, and a 10x difference changes the VPS size.
- TallyPrime or ERP 9, single PC or Tally Server, one company or several.
- Is e-invoicing and e-way bill applicable to their turnover, and is there budget for the India Compliance GST API account?
- Is the ERPNext to Tally write path needed during the parallel period?
- VPS provider: can it resize RAM, CPU and disk without a rebuild, does it offer snapshots, and which datacenter?
- Backup retention and recovery expectations from the boss and their accountant.
- Which S3 file-storage app for Frappe v16 is maintained.
