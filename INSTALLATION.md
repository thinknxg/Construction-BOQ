# Installation

## 1. Get the app onto your bench

Unzip this archive so that the `construction_boq` folder sits under your bench's `apps/`
directory (i.e. `apps/construction_boq/...`), or place it anywhere and point bench at it:

```bash
cd ~/frappe-bench
# if you unzipped elsewhere, copy/move it into apps/:
cp -r /path/to/construction_boq apps/construction_boq
```

## 2. Install requirements and register the app

```bash
cd ~/frappe-bench
./env/bin/pip install -e apps/construction_boq
bench --site your-site.local install-app construction_boq
```

`install-app` will run `after_install`, which:
- creates the BOQ Manager / BOQ Estimator / Site Engineer roles
- adds the `against_boq` / `against_boq_item` custom fields to Material Request Item,
  Purchase Order Item, Purchase Receipt Item, Purchase Invoice Item and Stock Entry Detail
- creates the BOQ Settings singleton with sensible defaults (10% overhead, 12% margin,
  5% retention)
- creates the "BOQ Approval Workflow" against the BOQ doctype
- creates the "BOQ Standard" print format

## 3. Migrate (if you add the app to an existing bench without a full reinstall)

```bash
bench --site your-site.local migrate
bench build --app construction_boq
bench restart
```

## 4. Assign roles

Give **BOQ Manager**, **BOQ Estimator** and/or **Site Engineer** to the relevant users
(User > Roles), alongside their existing thinkNXG ERP roles (e.g. Purchase User, Stock User)
so they can also action the Material Requests / Purchase Orders / Stock Entries the BOQ
app creates or links against.

## 5. Typical flow

1. Set up **Labour Rate** / **Equipment Rate** masters and **BOQ Section** work
   classifications (Civil, Electrical, RCC Work, etc.).
2. Build **Rate Analysis** records for your standard work items (e.g. "RCC M25 — 1 m3"),
   adding Material/Labour/Equipment rows; the engine computes direct cost, overhead,
   cost rate, margin and selling rate automatically.
3. Create a **BOQ** against a Project, add BOQ Items (optionally pulling rate/selling
   rate from a Rate Analysis), and submit — this starts the workflow and creates the
   BOQ Procurement Tracker rows.
4. Use **Create Material Request** on the BOQ to raise requirements; continue the normal
   thinkNXG ERP purchase flow (RFQ > Supplier Quotation > Purchase Order > Purchase Receipt >
   Purchase Invoice) — each of these, once tagged against the BOQ line, feeds back into
   the tracker automatically.
5. Log progress with **Measurement Sheet**, then generate an **RA Bill** from it and
   create the **Sales Invoice** for client billing.
6. Track spend against budget any time via the **BOQ vs Actual** report — the main
   dashboard for the app.
7. When quantities or rates change, create a **BOQ Revision** to snapshot and compare
   against the previous version.

## 6. Customer portal access

For a client to see their own BOQs at `/boq_portal`:

1. Create/confirm a **Contact** for their user account, linked (Dynamic Link) to their
   **Customer**.
2. Give that user the **Customer** role so "My BOQs" appears in their portal sidebar
   (My Account).
3. Make sure the BOQ's `customer` field matches that same Customer — that's the only
   thing the portal filters on.

Internal staff with the System Manager role see all BOQs on the portal, not just one
customer's, which is useful for a quick client-facing preview before sending someone
their login.

## Upgrading an existing installation

If the app is already installed on your site, replace the app folder and run:

```bash
bench --site your-site.local migrate
bench build --app construction_boq
bench restart
```

`after_migrate` idempotently creates the new roles, custom fields (`budget_head` on MR / PO / PI
items, `tender` on Purchase Order), workflow states/actions and the Tender and Engineering Document
workflows. Nothing already configured is overwritten.

## Setting up budget control

1. Create **Budget Heads** (e.g. "Civil Materials" = Material) and list the expense accounts whose
   project-tagged GL entries count as actual spend. Several heads may share an account (e.g. Cost of
   Goods Sold used by Section 100 and Section 200); see "Shared accounts" below.
2. On **BOQ Sections**, set the default head and the per-cost-type heads (child sections inherit).
3. Create a **Project Budget** for the project, pick the BOQ, click **Allocate from BOQ**, review the
   targets, choose Warn or Stop and the thresholds, then submit.
4. Material Requests created from the BOQ get their budget head automatically; for manual MRs/POs,
   set Budget Head and Project on the item rows. Only rows with both are checked.

To change targets later, open the submitted Project Budget and use **Create > Budget Revision**.
Budgets submitted before this version are backfilled on migrate so their current targets become the
original targets.

### Shared accounts (e.g. Cost of Goods Sold)

The app registers **Budget Head** as an thinkNXG ERP Accounting Dimension, so `budget_head` exists on GL
Entry and on Journal Entry, Purchase Invoice, Purchase Receipt and Stock Entry lines, and thinkNXG ERP copies
it into the GL. Actual spend is then attributed as follows:

- an entry **tagged** with a Budget Head counts for that head (on any account mapped in the budget);
- an **untagged** entry on an account used by only one head counts for that head;
- an **untagged** entry on a **shared** account counts for no head and is shown as **Unattributed** on the
  Project Budget and in Budget Variance. The **Unattributed Project Costs** report lists those entries
  with the candidate heads.

Lines created from the BOQ (Material Request, Purchase Order, Tender PO, and Purchase Invoice /
Purchase Receipt / Stock Entry lines that carry the BOQ link) get their Budget Head automatically. For
other transactions, especially Material Issue stock entries posting to Cost of Goods Sold and Journal
Entries, set Budget Head on the line. To fix an entry already posted untagged, either amend the
transaction with the Budget Head, or post a Journal Entry that credits the account untagged and debits
the same account tagged with the right head (same project); this moves it out of Unattributed.

Actual spend comes from GL Entries carrying the project, so make sure Purchase Invoices, Stock
Entries (material issue) and Journal Entries are tagged with the Project.

## Validation performed before packaging

- Every DocType JSON parsed successfully (`json.load`)
- Every Python controller/report/utility file compiled successfully (`py_compile`)
- Every client script passed a Node syntax check (`node --check`)
- Every Link/Table field points to a DocType that exists in this app or in thinkNXG / thinkNXG ERP
- Business logic (tender rules and scoring, revision lettering/locking, BOQ-to-budget allocation,
  overrun warn/stop/override decisions, budget revision apply/revert/ordering and the edit lock)
  exercised against a stubbed frappe module
