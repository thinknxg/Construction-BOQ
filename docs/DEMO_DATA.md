# Demo dataset: Estimate to Installation

A repeatable, end-to-end demo for thinkNXG Estimate (Construction BOQ). It is created with the app's own documents, methods and checks. Nothing is written around validation or an approval workflow, and no data is hard-coded in the frontend.

**Use it on a test or demo site only.** It creates its own Company and changes two site settings (listed below). Do not run it on a production site.

## Load

Prerequisites: a site with thinkNXG ERP set up (setup wizard completed), this app installed and migrated (`bench --site <site> migrate`), and a background worker running (`bench start`). Without a worker the job queue fills up during seeding and reset.

```bash
bench --site <site> execute construction_boq.demo.seed.run
bench --site <site> execute construction_boq.demo.validate.run
```

`seed.run` is idempotent: every record has a DEMO name or marker and is looked up before it is created, so a second run adds nothing. It stops at the first error and leaves what was created so far; run it again after fixing the cause.

Changes the seeder makes outside its own records: it enables *Enable Operations & Job Cards* in Manufacturing Settings and *Require QC before dispatch* in BOQ Settings. It creates the Company "NXG Demo Fabricators" (abbreviation NDF, INR, India) with its warehouses and chart of accounts.

## From the desk (no shell needed)

System Managers get a **Demo Data** button group in **BOQ Settings**: *Load Demo Data*, *Validate Demo Data*, *Remove Demo Data*. Each starts a background job (long queue, up to one hour) and reports progress and the result on screen. Only one job runs at a time. This needs a running background worker, which thinkNXG Cloud provides.

Safety: the buttons refuse to load or remove when the site already holds submitted sales, purchase or stock records of another Company. To override on a site you know is a test site, set `allow_demo_data` to 1 in the site config. The same confirmation text as the shell route applies, and the buttons call the same code, so the results are identical.

## Reset

```bash
bench --site <site> execute construction_boq.demo.reset.run                 # transactions and project data
bench --site <site> execute construction_boq.demo.reset.run --kwargs '{"masters": 1}'   # also the DEMO masters
```

Scope is the demo data only: documents of the demo Company, records named `DEMO-...`, the demo Product Designs. Submitted documents are cancelled newest first, then deleted. A record that something outside the demo still links to is kept and listed. The ledger rows of cancelled demo vouchers (original plus reversal, net zero) are removed so the documents can be deleted. The reset does not switch the two site settings back, and it keeps the Company.

## What is created

| Area | Records |
|---|---|
| Masters | 3 customers, 5 suppliers, 45 DEMO items (profiles, glass, hardware, accessories, finished goods), 14 Profiles in 5 Profile Systems, 6 colours, 6 glass types, 6 fabrication operations, 2 QC checklists |
| Projects | DEMO-PRJ-001 NXG Commercial Office Complex (ABC Infrastructure Pvt Ltd, Kochi), DEMO-PRJ-002 and DEMO-PRJ-003 with their own labour and transport rates |
| Estimates | DEMO-EST-001 Windows, -002 Glass Partitions, -003 Curtain Wall (main project); -004 and -005 on the small projects. 15 works, 157 component rows, Colour as the single source of truth |
| Design | 5 Product Designs (4 approved, 1 pending), signed Drawing Approvals |
| Engineering | 12 Engineering Documents (cutting, glass and hardware lists per approved design) |
| Costing | 4 Product Costings (cost sheets) with a Window Pricing Rule and Fabrication Rules |
| Sales | DEMO-QT-001..003 and DEMO-SO-001..003 (GST 18%, payment terms, delivery terms, discount, customer PO) |
| Procurement | opening stock, 5 Material Requests (3 received, 1 ordered, 1 pending), Purchase Orders per supplier, Purchase Receipts |
| Production | 4 BOMs, 6 Work Orders (5 submitted), 30 Job Cards with completed and rejected quantities, employees and time logs, material transfer and manufacture entries |
| Cutting | 4 Cutting Plans (optimised on 6000 mm bars, kerf, remnant records, waste); the 4th cuts from remnants released by the 1st |
| Quality | 12 Fabrication Inspections: Passed, Open (glass fitting pending) and Failed, one with a rework recorded |
| Delivery | 3 Delivery Notes, each shipped from a Work Order with a Passed inspection |
| Installation | 3 Installation Notes: signed off and submitted, open snag list, in progress |

Navigate by the links on each document: Estimate to Quotation to Sales Order to Work Order to Job Card to Fabrication Inspection to Delivery Note to Installation Note.

## Validation

`validate.run` reads the database and prints PASS or FAIL per check; nothing is written. It checks counts, Estimate to Quotation to Sales Order links and totals, cost sheet recomputation, Work Order to BOM to Sales Order links, Job Card coverage, Material Request and Purchase Order and Receipt state, cutting plan bar arithmetic and remnant rules, the QC gate, installation records and rate independence between projects.

## Verified

Run on a test bench: `reset`, `seed` and `validate` on a site that had already held the demo (69 of 69 checks pass), a second `seed` run adding nothing, and a clean-room `seed` plus `validate` on a fresh site after the setup wizard and `migrate` (69 of 69). The pure-Python unit tests pass.

Not verified: a production site, a site without a background worker for long runs, and the browser forms. The dataset has not been walked through in the desk UI.

## Limits and differences from the brief

- **Estimate has no Project link.** The project is carried in the project title; Quotation, Sales Order and the other documents use the Project link.
- **No stored "Engineering List" document.** The cutting, glass and hardware lists are computed from the approved Product Design; the 12 Engineering Documents are the registered, revisioned list files.
- **Shortage quantities are ratio-matched, not the brief's absolute figures.** Opening stock is set so profile, glass, hardware and gasket fall short by the same proportions as the brief's table (about 64%, 67%, 62.5%, 62.5% of the requirement in stock). The absolute numbers follow from the real quantities of the estimates.
- **Fabrication Inspection has Open, Passed and Failed only.** There is no Rework or Pending state: Pending is an Open inspection with an empty check, Rework is a failed check that was corrected and re-inspected on the same record. A Failed inspection blocks dispatch of its Work Order until the same inspection is re-passed.
- **Installation Note has no snag-list table.** Snags are recorded as failed checks with remarks and in the note remarks; a Note with a failed check cannot be submitted.
- **DEMO-EST-003 is Draft** while a Quotation, Sales Order and BOM exist for it, as the brief sets the statuses.
- **Document names** are forced for Projects, Estimates, Quotations, Sales Orders and Engineering Documents (`DEMO-...`). Other documents keep their naming series.
- **Late receipts.** Several Sales Orders share materials but are requested per order, so a Material Receipt "DEMO late supplier receipts" tops up the stock before the material transfer.
- **Cutting reuse depends on the optimiser.** It uses a remnant only when that does not cost more stock bars, so the 4th plan is sized (4 units) to show reuse.
- Reset needs the background worker to keep up; with none, the queue limit can stop it. Clear the queue and run it again.

## Fixes this work needed in the app

- `Work Order` creation from a Sales Order did not load the BOM's operations and required items, so no Job Cards were created. `make_work_orders` now loads them.
- `make_work_orders` read the Work-in-Progress and Finished Goods warehouses from Manufacturing Settings only; v16 keeps them on the Company. The Company value is used first.
- The Project Revision accounting dimension was registered but its column was only added by a queued job. Without a worker the budget check failed on every posting. The column is now added immediately.
