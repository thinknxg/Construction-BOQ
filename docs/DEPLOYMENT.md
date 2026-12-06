# thinkNXG Estimate (Construction-BOQ) – deployment and acceptance guide

Target: thinkNXG / thinkNXG ERP **v16**, MariaDB. The app is `construction_boq` (module "Construction BOQ").
**Nothing in this repository has been run on a live site by its author.** Treat the first install as an acceptance
test and follow section 4 before using real data.

## 1. Install / upgrade
```bash
bench get-app https://github.com/thinknxg/Construction-BOQ --branch <branch>
bench --site <site> backup --with-files          # always, before migrating
bench --site <site> install-app construction_boq   # first install only
bench --site <site> migrate
bench build --app construction_boq
bench restart
```
`migrate` runs the app's patches (all idempotent) and `after_migrate` hooks (custom fields on BOM, Work Order, Job Card,
Operation, Quotation/Sales Order/Delivery Note Item, Installation Note). Newer patches: `opening_type_attributes` (direction required on sliding / hinged types) and `designer_phase3b` (Product Design colour becomes a Link to Colour; existing free-text colours are created as Colour records).

Branches are stacked: `phase2 → phase3 → … → phase8`. Merge in order, or merge only the latest, which contains all earlier work.

## 2. Roles and permissions
| Role | Access to the window/door modules |
|---|---|
| System Manager, BOQ Manager | full (create/write/delete) on every doctype added by the phases |
| BOQ Estimator | create/write/report, **no delete** |
Delete is limited to the two manager roles on Cutting Plan, Profile Remnant, Fabrication Inspection, Fabrication Route,
QC Checklist Template and Product Design (enforced by a repository test). Approved Product Designs are locked; changes need a new revision.
Add shop-floor roles (e.g. a production supervisor) in *Role Permission Manager* if you need them: none are invented here.

## 3. Configuration checklist (in this order)
1. **BOQ Settings** – Estimate quantity rules (Fasteners & Gaskets, Silicone defaults are seeded); optionally *Require Passed Fabrication Inspection Before Dispatch*.
2. **Masters** – Material Types, Product Categories, Opening Types (seeded), Glass Types (+ Stock Item, wastage %), Hardware Sets.
3. **Profile System** – profiles (each with a Stock Item, stock length, kerf, allowance, waste %), parameters, cutting rules, glass formulas. No manufacturer data ships with the app.
4. **thinkNXG ERP side** – Items with UOMs (metre / bar-Nos for profiles, square metre / Nos for glass, Nos for hardware), Workstations, Manufacturing Settings (WIP + FG warehouses).
5. **Fabrication Routes** – operation sequence with workstation and time per material type (optional category).
6. **QC Checklist Template** – review the seeded tolerances (they are starting values, not a standard).
7. Multi-company: Cutting Plans and Profile Remnants carry a Company; a remnant with no company is shared. Material Requests use the Sales Order's company.

### 3a. Costing, import and portal (Phase 9)
* Create **Colours** (with surcharge %) and set **Price Lists** with Item Prices for profiles, glass and hardware; classify Items with *Window / Door Component*.
* Profile catalogue: *Profile list ▸ menu ▸ Download Catalogue Template*, fill it, then *Import Catalogue (CSV)* (dry run first). Material Types and Profile Systems must exist.
* Product Design ▸ Engineering ▸ New Cost Sheet ▸ Calculate. Rates come from the chosen Price List, then the Profile's cost per metre; never Valuation Rate.
* Portal: give customers a portal User linked to a Contact of the Customer; they see `/window_orders`.
* Review the three seeded E-mail Templates and edit the wording.

## 4. Acceptance test on a staging site
Run the automated tests, then the end-to-end walk-through.
```bash
bench --site <site> run-tests --app construction_boq
python3 -m unittest discover -s construction_boq/tests -t .      # no site needed (pure + repository checks)
```
Walk-through (each step creates a standard document):
1. Profile System with 2 profiles + cutting rules + glass type + hardware set → Product Design (quick layout) → **Approve**.
2. Estimate with a Work linked to the design → components priced from Item Group rates → **Production ▸ Create BOMs** (review, submit the BOM).
3. **Production ▸ New Cutting Plan** → Generate → compare bars with *Profile Consumption* → Release; export CSV.
4. Quotation from the Estimate → Sales Order (design carried across) → **Production ▸ Material Shortage / Material Request** → **Create Work Orders**.
5. Submit Work Order → Job Cards show cutting/glass/hardware instructions → **Quality ▸ Create Inspection** → record readings.
6. Delivery Note (gate on: blocked until the inspection Passed) → Installation Note (checklist + sign-off).
7. Reports: Production Status, Fabrication Quality Summary, Estimate Pipeline; the workspace shows the production number cards and charts.

## 5. Backup, rollback
Restore the pre-migrate backup (`bench --site <site> restore <file>`) to roll back; patches are not reversible.
Custom fields created by the app can be removed from *Customize Form* if the app is uninstalled.

## 6. Known limits (see docs/ROADMAP.md for the full list)
Heuristic (not exact) bar nesting; no 2-D glass nesting; no vendor-specific CNC formats; no pricing engine beyond Item Group
rates; availability ignores reservations; costing is not fed back from engineering quantities into the Estimate.


## Checking a test site
After `bench --site <site> migrate`:
* `bench --site <site> run-tests --app construction_boq` (needs `allow_tests` in the site config and the `payments` app installed, which thinkNXG ERP's test fixtures use).
* `bench --site <site> execute construction_boq.tests.site_qa_meta.run` (DocTypes and reports), `...site_qa_hooks.hooks`, `...site_qa_hooks.workspace`, `...site_qa_print.run` (print formats, Client Scripts).
