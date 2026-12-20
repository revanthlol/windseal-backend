# Windseal Backend (`windseal_core` + `infra` + `tally-agent`)

Base implementation of the **Windseal ERP + CRM** backend as defined in [Windseal ERP + CRM Architecture and Tech Stack.md](Windseal%20ERP%20+%20CRM%20Architecture%20and%20Tech%20Stack.md).

Designed so **Tally schema unknowns do not block backend development**: all Tally-specific parsing, mapping, and reconciliation logic lives inside `apps/windseal_core/windseal_core/adapters/tally/` and reads company-specific overrides from the `Windseal Tally Mapping` DocType.

## Repository layout

```text
.
├── apps/windseal_core/          # Installable Frappe v16 app (ERPNext + CRM + India Compliance)
│   ├── setup.py / pyproject.toml
│   └── windseal_core/
│       ├── hooks.py             # Fixtures, scheduler events, doc events, API hooks
│       ├── adapters/tally/      # ONLY place that knows Tally XML/schema exists
│       ├── api/v1/              # Versioned REST/RPC API (/api/method/windseal_core.api.v1.*)
│       ├── fixtures/            # Custom fields, roles, property setters
│       ├── windseal_core/doctype/ # Sync, Ownership, Mapping, Reconcile, Idempotency, Outbox
│       ├── utils/               # Auth, idempotency, ownership guards, pagination, webhook dispatch
│       └── tests/               # Unit tests runnable standalone with pytest
├── tally-agent/                 # Go Windows service (outbound WebSocket, SQLite delta buffer, XML poller)
├── infra/                       # frappe_docker overrides, Caddy, MariaDB, Redis, n8n, backup/ops scripts
└── docs/                        # OpenAPI 3.1 contract, DB schema, Tally intake checklist, runbook
```

## Quick start (local verification)

```bash
make test                  # Runs Python + Go unit tests (no Frappe bench needed)
make validate              # Validates all JSON, YAML, and shell scripts
make build-agent           # Builds Linux Tally agent binary
make build-agent-windows   # Cross-compiles static Windows .exe for the Tally PC
```

## Documentation

- [Domain Model (Windseal Hardware Industries)](docs/domain-model.md)
- [What's Left (Detailed Go-Live Checklist)](docs/whats-left.md)
- [Phased Plan & Timeline](docs/phases.md)
- [Database Schema & DocTypes](docs/database-schema.md)
- [OpenAPI 3.1 Spec](docs/api/openapi.yaml)
- [Frontend Integration Quickstart](docs/frontend-quickstart.md)
- [Setup & Run Guide (Local + VPS)](docs/setup-and-run.md)
- [Tally Intake Checklist](docs/tally-intake-checklist.md) — send to the business/accountant to fill in the missing company-specific Tally details.
