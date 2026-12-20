# Windseal Hardware Industries — Domain Model & ERP Architecture

Tailored to **Windseal Hardware Industries** ([windsealhardware.com](https://windsealhardware.com/)), an **ISO 9001:2015 certified** manufacturer and pan-India distributor of **uPVC & aluminium door/window hardware, tools, and accessories** (authorized distributor for **SIEGENIA** and **Wacker**; 10-year product & powder-coating warranty; 1,000+ B2B clients).

## Design rule: reuse ERPNext core, stay lean

Zero parallel shadow tables were invented for standard ERP concepts:

| Business Concept | Stock ERPNext DocType Reused | Custom Windseal Additions (Minimal) |
| --- | --- | --- |
| Hardware categories (13 lines) | `Item Group` | Seeded in `domain.py` |
| Brands (`Windseal`, `SIEGENIA`, `Wacker`) | `Brand` | Seeded in `domain.py` |
| Units (`Nos`, `Pair`, `Set`, `Meter`, `Roll`, `Box`, `Carton`, `Kg`) | `UOM` | Seeded in `domain.py` |
| Technical hardware specs | `Item` | `ws_system_type`, `ws_material`, `ws_finish`, `ws_profile_series`, `ws_size_mm`, `ws_load_capacity_kg`, `ws_pack_qty`, `ws_is_manufactured` |
| 10-year warranty policy | `Item.warranty_period` + `Sales Invoice.posting_date` | `ws_warranty_applicable` + live `catalog.check_warranty` calculation |
| Multi-branch footprint (HO, Factory, LB Nagar, Bengaluru, Kolkata) | `Warehouse` | Seeded in `domain.py` |
| Pan-India sales zones (9 regions) | `Territory` | Seeded in `domain.py` |
| B2B segments (`Fabricator`, `Dealer`, `Distributor`, `Builder / Project`, `OEM`, `Retail`) | `Customer Group` | `ws_preferred_branch`, `ws_credit_tier` |
| Project / website enquiries | `Lead` | `ws_project_name`, `ws_preferred_branch`, `ws_estimated_openings`, `ws_product_interest` + public `catalog.submit_enquiry` |
| Pan-India transport dispatch | `Sales Order` & `Sales Invoice` | `ws_dispatch_branch`, `ws_transporter_name`, `ws_lr_number` |

## Real-world flows supported right now

1. **Public catalogue / dealer enquiry (`windsealhardware.com`)** → `POST catalog.submit_enquiry` → creates CRM `Lead` with project/openings metadata → triggers n8n alert webhook (`/webhook/windseal-event`) for branch sales team.
2. **Product catalog & technical spec search (frontend / B2B ordering portal)** → `GET catalog.list_catalog` filtered by `item_group`, `brand`, `system_type`, `material`, `finish`, `min_load_kg`, or search.
3. **Multi-branch fulfillment check** → `GET catalog.list_branches` + `GET catalog.branch_stock?warehouse=...&low_stock_only=1` (reads live `tabBin`).
4. **Fabricator quote-to-order-to-dispatch** → `Lead` → `Quotation` → `Sales Order` (with `ws_dispatch_branch`, transporter, LR number) → `Sales Invoice` (India Compliance GST + e-invoice/e-way bill when enabled).
5. **10-year warranty verification** → `GET catalog.check_warranty?sales_invoice=...&item_code=...` computes expiry and days remaining from invoice posting date without maintaining a separate warranty table.
6. **Executive / branch KPI overview** → `GET catalog.business_overview` returns revenue, open orders, receivables, payables, open leads, active SKUs, and low-stock bin count in **one single request**.

## Brainstormed future modules (enable only when business actually asks — zero bloat today)

- **Bowrampet Factory Manufacturing (stock ERPNext `BOM`, `Work Order`, `Job Card`):** Track raw material (zinc alloy, aluminium extrusions, nylon, SS bearings, powder coat) → finished rollers/ESPAG/handles and batch QC (ISO 9001:2015 traceability).
- **Tiered Dealer/Distributor Pricing (stock ERPNext `Price List` + `Pricing Rule`):** Map `ws_credit_tier` (`Standard`/`Silver`/`Gold`/`Key Account`) to automatic volume discounts and credit limits.
- **Warranty Claim Workflow (stock ERPNext `Warranty Claim` / `Issue`):** Attach defect photos (stored on S3), link to `Sales Invoice`, and track replacement dispatch.
- **Inter-Branch Stock Transfers (stock ERPNext `Stock Entry - Material Transfer`):** Replenish LB Nagar, Bengaluru, and Kolkata branches from Bowrampet Factory based on `low_stock_bins`.
- **Field Sales & Territory Visit Tracking:** Mobile check-ins for regional reps (AP, TN, KL, North, North-East, North-West) mapped to `Territory`.
