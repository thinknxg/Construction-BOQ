# thinkNXG Estimate – Architecture (Phase 1)

Status: living document. Facts below come from inspecting this repository; items marked **unverified** could not be
checked in the authoring environment (no bench / MariaDB / browser was available).

## 1. Repository audit

| Question | Finding |
|---|---|
| App type | A proper **thinkNXG custom app** (`construction_boq`, module "Construction BOQ", `hooks.py`, `patches.txt`, fixtures). `required_apps = frappe, erpnext`. No standalone-app migration is needed. |
| Packaging | `setup.py` + `MANIFEST.in` were replaced by `pyproject.toml` (flit) so bench v16 recognises the app. |
| Frontend | No SPA. Native thinkNXG Desk: form scripts (`doctype/*/*.js`, `public/js/*.js` via `doctype_js`/`app_include_js`), jQuery/thinkNXG UI. New UI follows the same approach. |
| Database | MariaDB through the thinkNXG ORM; schema comes from DocType JSON, data fixes from `patches/`. |
| Existing Estimate | `Estimate` (autoname `EST-#####`) with child tables `Estimate Work` (one row per Work Title: size, qty, labour, transport, OH %, profit %) and `Estimate Component` (item, qty, rate, colour, colour amount, amount, work title). Totals are computed in `Estimate.validate`. Quotation is created by `utils/estimate_quotation.make_quotation`, one line per work. Lead → Estimate → Quotation → Project flow in `utils/lead_flow.py`. |
| Masters already present | `Colour` (carries the Default Estimate Amount), BOQ Section, Labour/Equipment Rate, Cost Component, Rate Analysis, Budget Head. |
| thinkNXG ERP integration already present | BOM override (`overrides/bom.py`, weight-based amounts), budget checks on Material Request / PO / PR / PI / Stock Entry, Project revision wiring, custom fields on Quotation / Project / Lead. |
| Reports / print formats | BOQ, budget, tender and procurement reports; Door-Window Schedule report + print formats; Job Order print format. |
| Tests | Almost none upstream (empty Estimate test). This work adds pure-Python tests that run without a site and thinkNXG integration tests. |
| thinkNXG / thinkNXG ERP v16 compatibility | Declared (`>=16.0.0-dev,<17`) and code follows v16 conventions, but **unverified on a running v16 bench**. First action on a real site: `bench migrate` + `bench run-tests --app construction_boq`. |

## 2. Layering

```
Desk UI (form scripts, grouped components view, later Product Designer page)
        │  whitelisted methods / doc events
Controllers (thin)   Estimate, Works Profile Template, Profile, …
        │
Services (pure, no DB, unit-testable)         Services (DB aware)
  utils/estimate_calc.py  ← mirrored 1:1 in JS    utils/works_profile.py  (templates, rates, sync)
  [planned] engineering/ (cutting, glass, hardware) [planned] pricing/ (costing, price lists)
        │
thinkNXG ERP standard documents: Item, BOM, Work Order, Job Card, Stock Entry, Material Request, PO, Quotation, Sales Order
```

Rules: engineering calculations (geometry, quantities) never import pricing code; pricing consumes their output.
Every formula lives in one Python service and has one JS mirror that is verified against it by an automated parity test.
The server is authoritative on save.

## 3. Data model (implemented)

```
Material Type ─┐
Product Category│
Profile System ─┴─< Profile (code, category, weight/m, stock length, kerf, allowance, waste, cost/rate per m, Item link)
Glass Type (category, thickness, cost/m², wastage, processing, supplier)
Opening Type (name → drawing symbol)
Product Design (revisioned) ─< Column (manual width or auto) ─< Cell (row, height or auto, opening, direction, glass) ; Profile System supplies frame / mullion face widths
  geometry: utils/product_geometry.py (pure) → drawing: utils/product_drawing.py (pure SVG) → utils/product_design.py (DB glue, jinja helper)

Works Profile Template ─< Template Work  (title, image, product category, material, system, default W/H/Qty)
                       ─< Template Component (work title, item, item group, qty, colour, colour amount)
                       ─< Template Rate (item group → rate)
        │ copied by value (never linked for pricing)
Estimate ─< Estimate Work (+ image, total_lm, perimeter, classification)
         ─< Estimate Component (+ item_group, rate_manual)
         ─< Estimate Item Group Rate   (project pricing snapshot)

BOQ Settings ─< Estimate Quantity Rule (item group, basis, divisor, multiplier)
```

### Pricing and snapshot principles
* Component rate = project Item Group rate copied onto the row; a hand-edited rate is flagged `rate_manual` and never overwritten. Valuation Rate is never read.
* Colour is the single source for colour-wise amounts. The colour amount is stored per component row (project value); the Colour master's Default Estimate Amount only supplies the initial default. Rates per Colour live in `Estimate Colour Rate` (project) and `Works Profile Template Colour Rate` (template), unique per colour and parent.
* Templates are copied into estimates; later template edits never alter existing estimates (`on_trash` merely clears the informational link).
* Existing data is protected by `patches/estimate_works_profile.py` (all legacy rows marked `rate_manual`).

### Automatic quantity rules
`Estimate Quantity Rule` rows in BOQ Settings map an Item Group to a basis per Work Title:
`Total LM`, `Perimeter` (per item), `Area` (m² × qty) or `Quantity`, then `/ divisor × multiplier`.
Defaults seeded by migration: Fasteners & Gaskets → Total LM; Silicone → Perimeter / 4. New rules need no code.

### Engineering (Phase 4)
```
Profile System ─< Parameter (name, value)   ─< Cutting Rule (scope, opening filter, profile, qty/length formula, angles, joint)
               glass_width_formula / glass_height_formula
Hardware Set (system + opening type) ─< item, qty formula per panel
utils/formula.py (safe evaluator) → utils/engineering_core.py (pure) → utils/engineering.py (DB glue) → reports / API get_engineering
```
Rules are data, never code: nothing assumes one manufacturer's dimensions, and formulas are validated on save.

## 4. thinkNXG ERP integration policy
Use standard BOM, Work Order, Job Card, Stock Entry, Material Request, Purchase Order, Sales Order. Extend them with
custom fields / child data (cutting instructions, drawing revision, work title) rather than parallel doctypes.
thinkNXG ERP core is not modified. The existing `ConstructionBOM` override is kept.

Production (Phase 5): `utils/bom_builder.py` (pure) converts engineering output to BOM rows in each Item's stock UOM;
`utils/production.py` creates the BOM (one unit per Work Title item), picks a Fabrication Route for operations, fills Job Card
instructions from the linked Product Design, and creates Fabrication Inspections. Custom fields are added on BOM, Work Order,
Job Card and Operation by `production.setup()` (after_migrate). Work Orders and Job Cards are created with standard thinkNXG ERP.

Cutting (Phase 6): `utils/cutting_optimizer.py` and `utils/cnc_export.py` are pure; `utils/cutting_plan.py` is the DB glue.
A piece occupies length + allowance + kerf (same footprint as `engineering_core.consumption`), so plan bar counts are never
below-estimate surprises relative to the indicative figures.

## 5. Branding
`app_title`, logo and apps-screen entry are thinkNXG Estimate. The module/workspace keys remain `Construction BOQ` on purpose:
renaming a module changes DocType ownership paths and would break upgrades; a controlled rename belongs to a dedicated migration.

## 6. Multi-company
Not yet implemented; see ROADMAP. Masters will get an optional Company field with permission query conditions.
