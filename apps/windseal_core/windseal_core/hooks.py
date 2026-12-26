app_name = "windseal_core"
app_title = "Windseal Core"
app_publisher = "Windseal Engineering"
app_description = "Custom fields, versioned API, reconciliation, and isolated Tally adapter for Windseal ERP + CRM."
app_email = "engineering@windseal.local"
app_license = "MIT"

required_apps = ["frappe", "erpnext"]

# Fixtures exported/imported automatically on bench migrate.
fixtures = [
    {
        "dt": "Role",
        "filters": [
            [
                "name",
                "in",
                [
                    "Windseal Admin",
                    "Windseal Sales",
                    "Windseal Accounts",
                    "Windseal Auditor",
                    "Windseal Tally Agent",
                    "Windseal n8n Automation",
                ],
            ]
        ],
    },
    {
        "dt": "Custom Field",
        "filters": [["module", "=", "Windseal Core"]],
    },
]

# Ownership guard & n8n webhook notification hooks.
doc_events = {
    "Customer": {
        "validate": "windseal_core.utils.hooks.enforce_document_ownership",
        "after_insert": "windseal_core.utils.hooks.emit_n8n_event",
    },
    "Supplier": {
        "validate": "windseal_core.utils.hooks.enforce_document_ownership",
    },
    "Item": {
        "validate": "windseal_core.utils.hooks.enforce_document_ownership",
    },
    "Sales Invoice": {
        "validate": "windseal_core.utils.hooks.enforce_document_ownership",
        "on_submit": "windseal_core.utils.hooks.emit_n8n_event",
    },
    "Purchase Invoice": {
        "validate": "windseal_core.utils.hooks.enforce_document_ownership",
        "on_submit": "windseal_core.utils.hooks.emit_n8n_event",
    },
    "Payment Entry": {
        "validate": "windseal_core.utils.hooks.enforce_document_ownership",
        "on_submit": "windseal_core.utils.hooks.emit_n8n_event",
    },
    "Journal Entry": {
        "validate": "windseal_core.utils.hooks.enforce_document_ownership",
    },
    "Lead": {
        "after_insert": "windseal_core.utils.hooks.emit_n8n_event",
    },
}

# Periodic maintenance & sync safety jobs (run on single RQ worker).
scheduler_events = {
    "cron": {
        "*/5 * * * *": [
            "windseal_core.utils.tasks.check_tally_heartbeat",
        ],
        "0 8 * * *": [
            "windseal_core.utils.tasks.send_low_stock_alerts",
        ],
        "30 8 * * *": [
            "windseal_core.utils.tasks.send_overdue_invoice_reminders",
        ],
        "0 9 * * 1": [
            "windseal_core.utils.tasks.send_weekly_digest",
        ],
        "0 3 * * *": [
            "windseal_core.utils.tasks.prune_idempotency_records",
        ],
        "30 3 * * *": [
            "windseal_core.utils.tasks.prune_old_sync_logs",
        ],
    }
}

after_install = "windseal_core.install.after_install"
