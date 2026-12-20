# Tally Intake Checklist (Send to Windseal / Accountant)

Fill this out before starting **Phase 2** so we can load exact mappings into `Windseal Tally Mapping` and run `frappe/tally_migrator` on a copy of their data.

## 1. Environment & Version
- [ ] TallyPrime or Tally.ERP 9? Exact version/release number?
- [ ] Single PC install or TallyPrime Server (multi-user)?
- [ ] Windows version & whether we can install a lightweight background service (`windseal-tally-agent.exe`) connecting out over HTTPS (`:443`).
- [ ] Exact company name(s) in Tally and current Financial Year start/end.

## 2. Data Volume
- [ ] Approximate counts:
  - Ledgers (Customers / Suppliers / Accounts): ___
  - Stock Items: ___
  - Vouchers per year (Sales, Purchase, Receipt, Payment, Journal): ___
  - How many years of history need to move as **invoices** vs **opening balances**?

## 3. Chart of Accounts, Tax & Custom Fields
- [ ] Export sample XML (even anonymized) of:
  - Master export (`Ledgers` + `Stock Items` + `Godowns` + `Units`)
  - One sample `Sales` voucher, `Purchase` voucher, `Receipt`, `Payment`, and `Journal`
- [ ] Any custom **voucher types** (e.g., "Export Sales", "Branch Transfer")?
- [ ] Any custom **UDFs / TDL add-ons** stored on masters or vouchers?
- [ ] Voucher numbering series rules (exact prefix/suffix/last number for GST continuity).

## 4. Compliance & Cutover Decisions
- [ ] Is **e-invoicing** and/or **e-way bill** mandatory for Windseal's turnover?
- [ ] Budget approved for India Compliance GST API account?
- [ ] Is **ERPNext → Tally write-back** required during the parallel run, or is Tally→ERPNext one-way mirror enough?
- [ ] Target retention period for statutory backups & RPO expectation (default in architecture: 24h RPO, nightly S3 backups).
- [ ] Name of accountant who will sign off `Windseal Reconcile Report`.
