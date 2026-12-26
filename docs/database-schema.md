# Windseal Database Schema & Custom DocTypes

All tables live in **MariaDB** (InnoDB, `utf8mb4`, 1 GB buffer pool, `skip-log-bin`). Core accounting/CRM tables come directly from **ERPNext v16**, **India Compliance**, and **Frappe CRM**. `windseal_core` adds only:

1. **113 Custom Fields** across 12 ERPNext DocTypes (sync metadata, soft deletes, Windseal product specs, branch profiles, and logistics)
2. **10 Custom DocTypes** (sync state, ownership enforcement, pluggable mappings, idempotency, reconciliation, outbox, and branch staff)

## Entity-relationship overview

```mermaid
erDiagram
    WINDSEAL_SYNC_SETTINGS ||--o{ WINDSEAL_ENTITY_OWNERSHIP : "has rules"
    WINDSEAL_SYNC_BATCH ||--o{ WINDSEAL_SYNC_LOG : "contains"
    WINDSEAL_SYNC_BATCH ||--o{ WINDSEAL_RECONCILE_REPORT : "audited by"
    WINDSEAL_RECONCILE_REPORT ||--o{ WINDSEAL_RECONCILE_LINE : "has lines"

    WINDSEAL_SYNC_SETTINGS {
        int sync_enabled
        string sync_phase "Mirror|Parallel|Cutover|Archive"
        int write_back_enabled
        int poll_interval_seconds
        float reconcile_tolerance
        string tally_company_name
        string tally_agent_status
        datetime last_heartbeat_at
        int last_alter_id
        string last_reconcile_status
    }
    WINDSEAL_ENTITY_OWNERSHIP {
        string entity_type
        string owner_system "Tally|ERPNext"
        datetime cutover_at
    }
    WINDSEAL_TALLY_MAPPING {
        string mapping_type
        string direction
        int is_active
        string tally_company
        string tally_name
        string erp_doctype
        string erp_name
        json transform_config_json
    }
    WINDSEAL_SYNC_BATCH {
        string batch_id PK
        string source
        string entity_type
        string status
        int from_alter_id
        int to_alter_id
        int total_records
        int failed_count
    }
    WINDSEAL_SYNC_LOG {
        string batch FK
        string entity_type
        string tally_guid
        int tally_alter_id
        string action
        string status
        string erp_doctype
        string erp_name
        string idempotency_key
    }
    WINDSEAL_IDEMPOTENCY_RECORD {
        string idempotency_key PK
        string endpoint
        string request_hash
        int status_code
        datetime expires_at
    }
    WINDSEAL_RECONCILE_REPORT {
        string name PK
        date report_date
        string overall_status
        float total_variance
        int drift_line_count
        int accountant_signoff
    }
    WINDSEAL_RECONCILE_LINE {
        string category
        string reference_key
        float tally_amount
        float erp_amount
        float variance
        string status
    }
    WINDSEAL_TALLY_OUTBOX {
        string reference_id PK
        string entity_type
        string erp_doctype
        string erp_name
        string action
        string status
        int attempts
        string confirmed_tally_guid
    }
```

## Custom fields added to standard ERPNext DocTypes

Applied to: `Customer`, `Supplier`, `Item`, `Sales Invoice`, `Purchase Invoice`, `Payment Entry`, `Journal Entry`, `Quotation`, `Sales Order`.

| Fieldname | Type | Indexed / Unique | Purpose |
| --- | --- | --- | --- |
| `tally_guid` | Data(128) | Unique + Indexed | Immutable upsert key (never match on voucher number/name) |
| `tally_source` | Data(128) | — | Source Tally company name |
| `tally_alter_id` | Int | Indexed | Last synced Tally AlterID |
| `sync_state` | Select | Indexed | `ERP Native`, `Synced`, `Pending`, `Conflict`, `Error`, `Soft Deleted` |
| `tally_last_synced_at` | Datetime | — | Timestamp of last sync write |
| `tally_total_amount` | Currency | — | Transaction DocTypes only — original Tally total for rounding/tax drift checks |
| `tally_soft_deleted` | Check | — | Set when GUID vanishes from Tally during periodic diff |

## Roles (RBAC)

| Role | Access |
| --- | --- |
| `Windseal Admin` | Full access, 2FA required, can flip entity ownership |
| `Windseal Sales` | CRM/Sales read & Lead creation |
| `Windseal Accounts` | Read reports, manage Tally mappings, sign off reconciliation |
| `Windseal Auditor` | Read-only access across sync & reconcile records |
| `Windseal Tally Agent` | API-only (`desk_access=0`), restricted to ingest/heartbeat/outbox endpoints |
| `Windseal n8n Automation` | API-only (`desk_access=0`), minimal read/idempotency access |
