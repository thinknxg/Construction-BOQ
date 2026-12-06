# thinkNXG Estimate – Roadmap and implementation status

Legend: ✅ implemented (code + tests written) · 🟡 partial · ⬜ not started.
"Verified" below means unit tests actually executed. Anything needing a thinkNXG site is **unverified** until
`bench --site <site> migrate && bench --site <site> run-tests --app construction_boq` has been run.

## Phase 1 – Audit and foundation
| Item | Status |
|---|---|
| Repository audit, architecture document | ✅ `docs/ARCHITECTURE.md` |
| thinkNXG app packaging (`pyproject.toml`) | ✅ wheel build checked |
| thinkNXG app title / logo / apps-screen entry | 🟡 module & workspace keys intentionally not renamed |
| Reusable calculation services, JS parity test | ✅ verified (unit + parity tests run) |
| Full branding of print formats, login page | ⬜ |

## Phase 2 – Estimation and profile systems
| Item | Status |
|---|---|
| Works Profile Templates (works, components, group rates, images) | ✅ unverified on site |
| Item Group-wise project rates, no valuation dependency | ✅ unverified on site |
| Project colour amounts | ✅ unverified on site |
| Work Title-wise components view with active highlight | ✅ UI unverified in browser |
| Profile images (thumbnail + hover preview) | ✅ UI unverified in browser |
| Total LM / Perimeter, configurable auto-qty rules | ✅ formulas verified; sync unverified on site |
| Masters: Material Type, Product Category, Profile System, Profile, Glass Type | ✅ doctypes + validation, unverified on site |
| Works table: product category / material / system | 🟡 fields added; selection does not yet filter components |
| Works table: unit rate, amount, status columns | ⬜ (net_amount exists) |
| Costing engine: separate labour/fabrication/coating/installation/wastage/discount/tax, dealer/contractor/retail price lists | ⬜ |
| Catalogue import from Excel/CSV with duplicate detection | ⬜ |
| Hardware Set / Gasket / Accessory / Colour masters, Opening Type, Cutting & Fabrication & Pricing Rules | ⬜ |
| Glass calculation formulas per system, glass order report | ⬜ |

## Phase 3 – Product Designer 🟡
| Item | Status |
|---|---|
| Opening Type master (16 seeded: fixed, sliding variants, casement, side/top/bottom hung, tilt & turn, French, bi-fold, folding, lift & slide, pivot) | ✅ unverified on site |
| Product Design doctype: size, material/system, columns (mullions) × panels (transoms), per-panel opening, direction, glass type | ✅ unverified on site |
| Geometry service: automatic distribution with manual overrides, frame/mullion widths from the Profile System | ✅ verified (unit tests) |
| 2D elevation SVG: frame, mullions, transoms, panels, opening symbols, dimensions, title/revision | ✅ verified (valid XML, element counts) |
| Printable drawing (print format → PDF) | ✅ unverified on site |
| Revision control: Approve locks the layout, New Revision copies to Draft and marks the old one Obsolete | ✅ unverified on site |
| Estimate Work ↔ Product Design link (size and classification) | ✅ unverified on site |
| Quick Layout dialog + live preview in the form | ✅ UI unverified in browser |
| Drag-and-drop editing on the drawing: drag mullions / transoms (also nested ones), click a panel to change opening, direction, glass, hardware set, handle, lock, split it or remove the split; server does every edit; pure resize/split logic unit-tested | ✅ logic unit-tested; drag, panel dialog and split checked in Chrome (Playwright); Approved designs are read-only |
| Nested splits (up to 4 levels, 2-8 parts, vertical or horizontal) through geometry, cutting (ML = mullion length), glass, hardware, drawing | ✅ unit-tested |
| Shaped frames: Arch Top, Gable Top, Raked Top (either side) on a springing transom, and Round / oval (one panel in a ring): shape panel, RISE / ARCL / ARCO / SLOPE / SLOPEO / SANG / ELLO / ELLI rule variables, rules limited to a frame shape, glass ordered by bounding area with true net area, drawing, real outline area in the cost sheet | ✅ unit-tested; full triangle / trapezium frames and curved-profile rolling not built |
| Combination units: finished designs side by side or stacked with a coupler profile; size, drawing, cutting (plus couplers), glass, hardware and costing follow the units | ✅ unit-tested; DB step unverified |
| Per product: colour (linked to Colour, tints the drawing), default glass type, default handle and lock; per panel: glass, hardware set override, handle (+ position), lock; added to the hardware schedule | ✅ unit-tested |
| Glass / hardware / colour selection per product, handle & lock configuration | ⬜ glass type per panel only |
| System-specific glass deductions in the drawing | ⬜ Phase 4 |

## Phase 4 – Engineering and material calculation 🟡
| Item | Status |
|---|---|
| Safe formula evaluator (arithmetic + min/max/abs/round/ceil/floor only; code, attributes, strings rejected) | ✅ verified (unit tests incl. injection attempts) |
| Per-Profile-System **cutting rules**: scope (Product / Mullion / Transom / Panel + opening filter), profile, qty & length formulas, angles, joint (mitre, butt, mechanical, welded) | ✅ logic verified; doctypes unverified on site |
| Per-system **parameters** usable in formulas; formulas validated on save | ✅ unverified on site |
| Cutting list generation from a Product Design (grouped by profile/piece/length/angle) | ✅ verified in core |
| **Glass sizes** per panel from system-specific width/height formulas, area, glass type | ✅ verified in core |
| **Hardware Sets** per system + opening type, qty formulas per panel, grouped hardware list | ✅ verified in core |
| Indicative profile **consumption**: cut length + kerf + allowance, waste factor, bars (ceil) | ✅ verified in core |
| Estimate aggregation (work quantity × per-unit result) | ✅ unverified on site |
| Reports: Profile Cutting List, Glass Cutting List, Hardware Schedule, Profile Consumption (by Product Design or Estimate) | ✅ unverified on site |
| Rule data for any real manufacturer system (none shipped: every system must be configured by its owner) | ⬜ by design |
| Glass build-up (IGU / laminated: panes, spacer, interlayer), edge processing (Glass Edge Process, rate and optional service Item), Glazing Schedule report; glass ordered as its panes | ✅ pure logic unit-tested; doctypes unverified on site. Curved glass is on the bounding rectangle (marked approximate) |
| Beading and gasket rules as their own rule types (glass size variables GW / GH, sides, adjust, multiplier, waste); GW / GH also in panel cutting rules and hardware sets | ✅ unit-tested; skip curved / sloping panels (use cutting rules with ARCL / SLOPE / ELLI) |
| Feeding computed quantities back into Estimate components (Apply Engineering Quantities, marked rows, update / remove on rerun, typed rows protected) and costing (spacers, film, gaskets and edge Items join the BOM and the cost sheet) | ✅ plan logic unit-tested; DB step unverified on site |
| Nesting onto stock bars, remnants, optimisation | ⬜ Phase 6 (consumption here is only indicative) |

Formula variables (mm): `W H F M T IW IH NC NP` + system parameters; Transom adds `CW`; Panel adds `PW PH CW CI RI`.

## Phase 5 – Production 🟡  (BOM / Work Order / Job Card extensions, QC checklists)
| Item | Status |
|---|---|
| BOM from an Approved Product Design (profiles, glass, hardware; UOM-converted, errors listed instead of guessed); Estimate ▸ Production ▸ Create BOMs | ✅ unverified on site |
| Fabrication Route (material type / category → Operation + Workstation + time) copied into the BOM operations | ✅ unverified on site |
| Custom fields on BOM, Work Order, Job Card (design link) and Operation (`instruction_type`) | ✅ unverified on site |
| Job Card shop-floor instructions (cutting / glass / hardware list, scaled by card quantity) | ✅ unverified on site |
| QC Checklist Template + Fabrication Inspection (measurement tolerance and pass/fail, Job Card ▸ Quality ▸ Create Inspection) | ✅ unverified on site |
| Production Status report (Work Orders with a design, Job Card progress, failed QC, delayed) | ✅ unverified on site |
| Seeded: 16 fabrication-stage Operations and a standard QC checklist (tolerances are starting values, review them) | ✅ |
| Workstations and Fabrication Routes | ⬜ plant-specific, configure per site (BOM is created without operations if no route exists) |
| Glass Type and Profile need a Stock Item link; glass/profile UOM must be metre, square-metre or Nos type | note |
| Work Order creation, Job Card generation, stock transactions | standard thinkNXG ERP (not re-implemented) |
| Per-operation time tracking: Operation Time Tracking report (actual vs planned minutes per log, efficiency, group by operation / workstation / employee / work order / design / day / month, chart and summary cards) | ✅ calculation unit-tested; report unverified on site |
| Scrap and usable offcuts back to stock: draft Material Receipt on Release (BOQ Settings switch, offcut and scrap warehouses; metres for profiles, m² for glass; problems listed) | ✅ quantity logic unit-tested; Stock Entry step unverified on site |
## Phase 6 – Cutting optimization and CNC 🟡  (1-D optimiser, remnants, export adapters)
| Item | Status |
|---|---|
| Pure 1-D optimiser: first-fit / best-fit decreasing, best plan kept; kerf, allowance and end trim; remnants used first | ✅ unit-tested |
| Cutting Plan (from an Estimate or a Product Design x units): bars per profile, utilisation, reusable offcuts, scrap | ✅ unverified on site |
| Profile Remnant stock: consumed on Release, created from reusable offcuts, restored on Cancel Plan | ✅ unverified on site |
| Export adapters: Generic CSV, Saw List (text), JSON; registry for further adapters | ✅ unit-tested |
| Machine Format doctype: line templates (header / profile / bar / piece / footer, field placeholders, number formats, CRLF, decimal comma, extension) so any plain-text machine format can be defined from its specification, appears in the Export menu | ✅ renderer unit-tested; doctype unverified on site |
| Machine Format for glass plans (sheet and pane line templates, Glass Cutting Plan Export menu) | ✅ renderer unit-tested |
| Built-in Elumatec / Schirmer / Emmegi / Lisec files | ⬜ none shipped: each needs the machine's own specification (binary or checksummed formats cannot be templated) |
| Optimality: lower bound and "proven optimal" flag on every plan; branch-and-bound search (up to 60 pieces per profile, node-limited) that can find fewer bars or prove the count | ✅ unit-tested (beats the heuristic on a test case) |
| 2-D glass sheet nesting: Glass Cutting Plan (guillotine heuristic, best of up to 80 variants, trim, gap, rotation per Glass Type, sheet drawings, CSV) | ✅ unit-tested (no overlaps, bounds, clearance); doctype unverified on site |
| Glass Remnant: offcuts filled first, largest leftover per sheet kept, Release / Cancel like profile remnants | ✅ nesting unit-tested; doctype unverified on site |
| Exact (ILP) solver; offcut optimisation among equal-bar plans; keeping every leftover rectangle of a sheet | ⬜ |
| Remnants are not Stock Ledger entries (Profile / Glass Remnant are planning lists); the optional draft Stock Entry returns offcuts and scrap of new bars and sheets only | note |
## Phase 7 – Procurement, inventory, quotation, dispatch, installation 🟡
| Item | Status |
|---|---|
| Quotation from Estimate carries each Work's Product Design (Quotation Item / Sales Order Item / Delivery Note Item field `product_design`) | ✅ unverified on site |
| Material shortage for an Estimate or Sales Order: requirement (profiles by stock bars, glass area, hardware) minus stock and open POs; uses the latest Cutting Plan's bar count when one exists | ✅ unverified on site |
| Material Request (Purchase, draft) for the shortage | ✅ unverified on site |
| Sales Order ▸ Production ▸ Create Work Orders (needs a submitted BOM per item + design, and WIP / FG warehouses in Manufacturing Settings) | ✅ unverified on site |
| Dispatch gate: Delivery Note submit blocked unless each Work Order has a Passed inspection and no Failed one (BOQ Settings switch, off by default) | ✅ unverified on site |
| Installation: checklist + customer sign-off enforced on Installation Note submit (fields added only if the Installation Note doctype exists on the site) | ✅ unverified on site |
| Requirement maths, dispatch and sign-off rules | ✅ unit-tested |
| Reorder levels / MRP runs, supplier selection, RFQ, landed cost | ⬜ standard thinkNXG ERP (Item reorder, Material Request Plan, RFQ) is not re-implemented |
| Availability ignores stock reserved for other orders; quantities are not reservations | note |
| Existing Quotation rate is the Work's material price (`mat_price`), not `net_amount` incl. overhead and profit: confirm this is intended | ⚠ pre-existing, unchanged |
## Phase 8 – Reports, dashboards, permissions, multi-company, release 🟡
| Item | Status |
|---|---|
| Reports: Fabrication Quality Summary (per design, rejection %), Estimate Pipeline (estimate → quotations → sales orders → work orders → delivery notes) | ✅ summary logic unit-tested; reports unverified on site |
| Workspace dashboard: 5 number cards + 3 charts (designs, inspections, cutting plans, remnants) | ✅ unverified on site |
| Multi-company: Company on Cutting Plan and Profile Remnant (blank = shared); Material Request uses the Sales Order's company | ✅ unverified on site |
| Permissions: managers delete, estimators create/write; Approved designs locked; enforced by a static test | ✅ |
| Login page splash image and app logo (thinkNXG) | ✅ unverified on site |
| Repository integrity tests (JSON, links, patches, hook targets, reports, workspace) run without a site; found and fixed a wrong card link count and two controller-less doctypes | ✅ |
| Deployment and acceptance guide: `docs/DEPLOYMENT.md` | ✅ |
| Version `0.8.0` (not 1.0: no live-site verification yet) | note |
| Print formats beyond the Product Design drawing, e-mail templates, portal pages | ⬜ |
| Leftovers from Phase 2: costing engine / price lists, catalogue import, further masters | ⬜ |

## Known limitations
* A QA pass ran on a test bench (thinkNXG framework v16.63 and thinkNXG ERP v16.62 upstream code, MariaDB 10.11): clean install, migrate, 65 integration tests, 258 unit tests, 25 reports, 7 print formats, portal pages over HTTP. See "QA pass" below. Form scripts were syntax-checked and their server methods resolved, but not clicked through in a browser.
* The grouped components view and thumbnails are DOM-driven form scripts; check them in a browser, especially grid re-render behaviour.
* Rows sharing a Work Title are aggregated for LM / Perimeter / Area.

## Upgrade notes
`bench get-app <repo> --branch <branch> && bench --site <site> migrate` runs the two post-model-sync patches
(`estimate_works_profile`, `estimate_quantity_rules`, `product_designer_masters`, `production_masters`, `cutting_masters`, `sales_flow_masters`, `costing_portal_masters`, `project_rates_variant`, `works_amounts_masters`). All are idempotent.

## Phase 9 – Costing, catalogue import, masters, print formats, e-mail, portal 🟡
| Item | Status |
|---|---|
| Costing engine (pure): Price List rate → Profile cost fallback, colour surcharge on profile rows, labour from the Fabrication Route x Workstation hour rate, overhead %, margin %; Valuation Rate is never read | ✅ unit-tested |
| Product Costing doctype (Product Design ▸ Engineering ▸ New Cost Sheet), print format "Product Costing Sheet" | ✅ unverified on site |
| Colour master with profile surcharge %; Item classification field (Profile / Glass / Hardware / Gasket / Accessory / Consumable) instead of duplicate hardware/gasket/accessory doctypes | ✅ unverified on site |
| Catalogue import: Profile CSV (Profile list menu), validated first, row-level errors, all-or-nothing, template download | ✅ parsing/validation unit-tested; importer unverified on site |
| Print formats: Cutting Plan Sheet, Fabrication Inspection Report, Product Costing Sheet, Window Quotation (with drawings) | ✅ Jinja syntax-checked; rendering unverified on site |
| E-mail templates seeded (quotation cover, failed inspection, installation scheduled); never overwritten | ✅ unverified on site |
| Customer portal `/window_orders`: own Sales Orders, progress, approved drawings | ✅ status logic unit-tested; page unverified on site |
| Costing: a profile whose Item UOM is a bar/Nos type is costed in whole bars by default (conservative); BOQ Settings ▸ Bar-Unit Profiles Costed By = "Length used" costs only the fraction of a bar needed | ✅ rule unit-tested; BOM / procurement wiring unverified on site |
| Costing fed back: Costing Prices (Net Price of the newest cost sheet) and Apply Engineering Quantities | ✅ unit-tested, unverified on site |
| Catalogue import for glass, hardware, cutting rules; Excel (.xlsx) files; supplier price-list import into a chosen Price List | ✅ built in Phase 2c (see below); DB step unverified on site |
| No colours, hardware or prices are seeded: they are business data | by design |
| Portal: customer drawing sign-off (Approve / Request Changes, typed name, comments) stored as an immutable Drawing Approval tied to the drawing version; a revised drawing asks for review again | ✅ rules unit-tested; page and doctype unverified on site |
| Installation Note progress uses `Installation Note Item.prevdoc_docname` | unverified |
| Branding: all thinkNXG Estimate print formats carry the logo and a Powered by thinkNXG footer; login page name, logo, favicon and footer set on migrate only where Website Settings are blank. Customer-specific formats (Job Order, Door Window Schedule) keep their own letterhead | ✅ Jinja syntax-checked; rendering unverified on site |

### Estimate rate controls (Phase 9 addendum)
| Item | Status |
|---|---|
| Bulk selection in "Components by Work Title": select rows / whole Work Title / all; Set Colour, Set Qty, Move to Work Title, Reset to Project Rates, Delete | ✅ unverified on site (browser form script) |
| Colour-wise rates per project (`Estimate Colour Rate`; replaces Estimate Variant), copied from / saved to templates; manual amounts flagged and kept | ✅ rule unit-tested; doctypes unverified on site |
| Standard Labour and Transport rate on the Works Profile Template; project copy on the Estimate; changing it re-prices every Works row of that Estimate only | ✅ rule unit-tested; integration tests written, unrun |
| Fix: an Item Group rate propagated by the form was wrongly flagged "manual" on the next save, which froze that row against later group-rate edits | ✅ fixed, unit-tested |
| Patch `merge_variant_into_colour` maps Estimate Variants to Colours and copies rates and amounts unchanged, so saved estimates never change | ✅ |
| A template rate of 0 means "no default" (cannot be used to force a zero rate from a template) | note |

## Phase 2 leftovers (branch `feature/thinknxg-erp-phase2b-estimation-masters`)
| Item | Status |
|---|---|
| Works table: Unit Rate (Net Amount / Qty), Amount, Status columns; server, browser and parity-tested calculation; patch backfills old estimates | ✅ unit-tested, unverified on site |
| Components restricted by the work's Product Category / Material Type / Profile System (item picker tick box and components-grid Item query); Profile System gets a Product Category | ✅ rule unit-tested; UI unverified |
| Costing split: material, wastage, coating, labour, fabrication, installation, overhead, margin, discount, tax; hand-checked unit tests | ✅ unit-tested |
| Price tiers Dealer / Contractor / Retail via Window Pricing Rule (Price List + percentages + installation) | ✅ unverified on site |
| Fabrication Rule master (per unit / m² / perimeter / panel) feeding the cost sheet; Cutting Rule Template master with Apply to Profile System | ✅ unverified on site |
| Catalogue import: Excel (.xlsx) and CSV, duplicate detection (exact, similar spelling, in-file) with update / skip / error policy; Glass Types added | ✅ pure parts unit-tested incl. real xlsx; DB step unverified |
| Glass formulas per Opening Type and/or Glass Type on a Profile System; Glass Order report (by type and size, wastage, processing, supplier) | ✅ unit-tested; report unverified on site |
| Import from CSV / Excel: hardware, gaskets, accessories (Items), Hardware Sets, Cutting Rule Templates, supplier prices into a chosen Price List (branch `feature/thinknxg-erp-phase2c-imports-opening-types`) | ✅ pure parts unit-tested incl. real xlsx; DB step unverified |
| Opening Type attributes: description, product category, requires direction, min / max panel size; rules checked in Product Design (warn on save, block on Approve); patch sets direction on sliding / hinged types | ✅ rule checker unit-tested; UI unverified |
| Costing Prices: Estimate works take the Net Price of the newest cost sheet per tier as unit rate (or compare only), variance % column, warning above a BOQ Settings threshold, Quotation uses it for those rows | ✅ rule unit-tested incl. browser parity; UI unverified |


## QA pass (Phases 8 and 9 branch, test bench)
| Area | Result |
|---|---|
| Fresh install (thinkNXG ERP + this app) | ✅ no errors; masters seeded (16 Opening Types, 3 Material Types, 11 Product Categories, 16 Operations, QC checklist, 3 e-mail templates) |
| `bench migrate` | ✅ no errors; no skipped fixtures |
| DocType JSON | ✅ 86 DocTypes load; every Link / Table target exists; controller class names match |
| Reports | ✅ 25 load and run; Glass Order and Project Profit and Loss need their mandatory filters (by design) |
| Print formats | ✅ 7 render with real documents; no visible Frappe / ERPNext text; two customer-letterhead formats keep their own branding |
| Hooks, form scripts | ✅ every hook path resolves; every JS file passes `node --check`; Client Scripts parse |
| Portal over HTTP | ✅ guest redirected to login; customer sees only own orders; another customer is refused on a direct link; sign-off recorded; sidebar shown |
| Login page | ✅ thinkNXG Estimate logo, favicon and "Powered by thinkNXG" |
| Integration tests | ✅ 65 pass |
| Not covered | browser click-through of Desk form scripts, e-mail sending, scheduler jobs, a populated production database |
