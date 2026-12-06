# thinkNXG Estimate

A complete Bill of Quantities (BOQ) app for construction, built for thinkNXG ERP / thinkNXG v16.
It complements thinkNXG ERP's Project, Buying and Stock modules rather than duplicating them —
BOQ items drive Material Requests, and procurement/consumption flow back onto the BOQ
automatically for live budget-vs-actual visibility.

## What's included

**Masters**
- BOQ Section (tree) — Civil / Electrical / Plumbing style work classification
- Labour Rate, Equipment Rate, Cost Component
- BOQ Settings (single) — default overhead/margin/retention %

**Estimation**
- Rate Analysis + Rate Analysis Item — material/labour/equipment cost-up engine per unit
  (e.g. "RCC M25 — 1 m3"), computing direct cost, overhead, cost rate, margin and selling rate

**BOQ**
- BOQ + BOQ Item — header + priced line items, linked to Project, with a "Create Material
  Request" button, and totals (estimated cost, selling amount, margin) rolled up live
- Submittable, with a bundled workflow: Draft -> Submitted -> Estimated -> Approved ->
  Released -> In Progress -> Completed -> Closed

**Procurement tracking**
- Custom fields `against_boq` / `against_boq_item` added to Material Request Item,
  Purchase Order Item, Purchase Receipt Item, Purchase Invoice Item and Stock Entry Detail
- BOQ Procurement Tracker — one row per BOQ line showing required / requested / ordered /
  received / consumed / balance, kept in sync automatically on submit/cancel of the
  documents above
- BOQ Material Requirement — simple per-line requirement/request log

**Progress & billing**
- Measurement Sheet — periodic quantity measurement against each BOQ line, with
  cumulative qty, balance and progress %
- RA Bill — running-account bill generated from a Measurement Sheet, with retention
  handling and a "Create Sales Invoice" button
- BOQ Revision — snapshot + comparison of a BOQ against its previous revision
  (Added / Deleted / Modified / Unchanged, with qty/rate/amount variance)

**Reports (all under the Construction BOQ workspace)**
- BOQ Summary
- **BOQ vs Actual** — the main dashboard report: budget vs actual cost, variance, % used
- Material Consumption
- Procurement Status
- Project Cost Variance (rolled up per Project)

**Also included**
- A "BOQ Standard" print format that groups items by Work Section with a subtotal per
  section and a grand total
- Roles: BOQ Manager, BOQ Estimator, Site Engineer, Budget Controller, Tender Manager,
  Document Controller, Engineering Reviewer (created on install and on migrate)

## Design principle

The app deliberately does not duplicate thinkNXG ERP's accounting, inventory, item, supplier
or project functionality. It reuses Item, UOM, Item Price, Price List, Supplier, Customer,
Project, Warehouse, Material Request, Purchase Order/Receipt/Invoice, Stock Entry and
Sales Invoice, and only adds the construction-specific BOQ layer and the linkage between
BOQ lines and procurement/consumption.

**Project Budgeting & Cost Control**
- Budget Head master (Material / Labour / Equipment / Subcontractor / Overhead / Other), each mapped to
  one or more expense GL accounts; accounts may be shared between heads (e.g. Cost of Goods
  Sold) because spend is split by the Budget Head accounting dimension, with untagged entries on shared
  accounts reported as Unattributed rather than double-counted
- BOQ Sections carry a default head plus one head per cost type; blank fields inherit down the tree
- Project Budget (submittable, one active per project) with "Allocate from BOQ": each BOQ line's
  material/labour/equipment/subcontract/overhead cost is split onto its section's heads. Anything
  that can't be mapped is reported as Unallocated rather than silently dropped
- Live figures per head: requested (open MRs), committed (unbilled PO value), actual (GL Entries
  tagged with the project on the head's accounts), remaining, utilised %
- Overrun protection on Material Request and Purchase Order: warning on save, and on submit either
  a warning or a hard stop (per budget), with an override role. Unbudgeted heads are flagged too.
  A live alert on the MR/PO form shows the projected utilisation while lines are being entered
- Budget Variance report with chart and summary cards
- **Budget revisions**: once submitted, a budget's targets change only through an approved
  Project Budget Revision (direct edits are blocked). A revision captures current vs revised target per
  head, a reason category (Client Variation, Design Change, Scope Addition/Omission, Price Escalation,
  Reallocation, Contingency Release), a variation reference and justification. Rules: a target can't be
  revised below what is already committed + spent; a "Reallocation" must be net zero; new heads can be
  added. Approval workflow Draft -> Pending Approval -> Approved / Rejected (approver can't approve their
  own revision). Approval applies the change and re-numbers the budget revision; cancelling reverts it
  exactly, newest revision first. "Propose from BOQ Revision" turns a BOQ Revision's cost variance into
  proposed head changes. Original target, net revisions and current target are kept on every line
- Budget Revision Summary report (net change by reason, pending approvals); Budget Variance now shows
  original target, revisions and current target

**Tender & Bidder Management**
- Tender lifecycle via workflow: Draft -> Open -> Under Evaluation -> Awarded, or Cancelled
- Classifications with enforced rules: Open Tender, Selective Bidding (min 3 bidders),
  Negotiated Tender (max 3, justification required), Single Source (exactly 1, justification required)
- Items pulled from a BOQ, optionally limited to one work package (BOQ Section subtree)
- Bidders: invitation status + email invitations, bid status, supplier quotation link, late-bid flag,
  technical score, auto commercial score (lowest bid = 100), weighted score and rank
- Awarding a non-top-ranked bidder requires a justification; award records savings vs estimate
- One-click Purchase Order from the award, carrying BOQ and budget-head links (so it flows into
  procurement tracking and budget control)
- Tender Summary report: pipeline by status, response rates, savings

**Engineering Document Register**
- Drawings, Specifications, RFIs, Submittals and NCRs, auto-numbered DWG-/SPC-/RFI-/SUB-/NCR-
  (or your own document numbers), with type-specific fields
- Review workflow: Draft -> Under Review -> Approved -> Issued (reviewer cannot approve own document)
- Approved/Issued revisions are locked; "New Revision" supersedes the current one (A -> B ... Z -> AA,
  or 0 -> 1 -> 2) and restarts review. Full revision history with files is kept on the document
- Type rules: drawings/specs/submittals need a file for review, RFIs need a response, submittals a
  review code, NCRs a corrective action before approval
- Engineering Document Register report with overdue-RFI tracking

**Customer portal**
- `/boq_portal` — a logged-in customer sees their own BOQs as cards (name, project,
  status, estimated/selling totals)
- `/boq_portal/detail?name=<BOQ>` — items grouped by Work Section with subtotals (same
  grouping as the print format), an overall progress bar, a procurement/material status
  table, and their RA Bills with a PDF download link
- Access is enforced server-side: a portal user only ever sees BOQs belonging to the
  Customer linked to their Contact; System Managers see everything. "My BOQs" is added
  to the standard portal sidebar for users with the Customer role.

See INSTALLATION.md for setup steps.


## Estimate: Works Profile Templates

- **Works Profile Template** (Construction BOQ module): reusable set of Work Titles (each with a profile image),
  their components (Item Group + Colour + colour amount) and Item Group-wise rates. Select it on an Estimate to
  copy everything into the project; the template is never modified by project edits and later template edits never
  change existing estimates.
- **Item Group rates** are stored per project (Estimate > Item Group Rates) and copied onto component rows. Rates do
  not read Valuation Rate; a row edited by hand stays fixed.
- **Works table**: Quantity, Total LM = ((W x Qty) + (H x Qty)) / 100 and Perimeter = 2 x (W + H) / 100 (metres).
- **Automatic quantities**: BOQ Settings > Estimate Quantity Rules map an Item Group to Total LM, Perimeter, Area or Quantity
  (divisor / multiplier). Defaults: *Fasteners & Gaskets* = Total LM, *Silicone* = Perimeter / 4, per Work Title.
- Roadmap and architecture: `docs/ROADMAP.md`, `docs/ARCHITECTURE.md`.
- Demo data (load, reset, validate): `docs/DEMO_DATA.md`; guided walk-through: `docs/DEMO_MANUAL.md`.
- **Components by Work Title** view with an active-section highlight; the classic grid remains under "Components (grid view)".
- Tests: `python -m unittest construction_boq.tests.test_estimate_calc` (no site needed) and
  `bench --site <site> run-tests --app construction_boq` for the integration tests.

## Deployment
See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) for installation, configuration order, roles and the acceptance walk-through, and [docs/ROADMAP.md](docs/ROADMAP.md) for status by phase.
