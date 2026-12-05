# thinkNXG ERP – Roadmap and implementation status

Legend: ✅ implemented (code + tests written) · 🟡 partial · ⬜ not started.
"Verified" below means unit tests actually executed. Anything needing a Frappe site is **unverified** until
`bench --site <site> migrate && bench --site <site> run-tests --app construction_boq` has been run.

## Phase 1 – Audit and foundation
| Item | Status |
|---|---|
| Repository audit, architecture document | ✅ `docs/ARCHITECTURE.md` |
| Frappe app packaging (`pyproject.toml`) | ✅ wheel build checked |
| thinkNXG app title / logo / apps-screen entry | 🟡 module & workspace keys intentionally not renamed |
| Reusable calculation services, JS parity test | ✅ verified (unit + parity tests run) |
| Full branding of print formats, login page | ⬜ |

## Phase 2 – Estimation and profile systems
| Item | Status |
|---|---|
| Works Profile Templates (works, components, group rates, images) | ✅ unverified on site |
| Item Group-wise project rates, no valuation dependency | ✅ unverified on site |
| Project variant amounts | ✅ unverified on site |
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

## Phase 3 – Product Designer ⬜
Panel/grid model, opening types, 2D elevation canvas, drawing PDF. Next step: `Product Design` doctype (revisioned) with a
JSON panel tree + server-side geometry service; SVG renderer shared by canvas and PDF.

## Phase 4 – Engineering and material calculation ⬜
`Cutting Rule` per profile system (formula expressions evaluated in a restricted evaluator, not hardcoded), cutting list,
glass sizes, hardware sets, consumption and wastage.

## Phase 5 – Production ⬜  (BOM / Work Order / Job Card extensions, QC checklists)
## Phase 6 – Cutting optimization and CNC ⬜  (modular 1-D optimiser: FFD first; adapter-based machine exports)
## Phase 7 – Procurement, inventory, quotation, dispatch, installation ⬜
## Phase 8 – Reports, dashboards, permissions, multi-company, release ⬜

## Known limitations
* Nothing here has been run on a Frappe v16 site; DocType JSON, patches and form scripts are unverified there.
* The grouped components view and thumbnails are DOM-driven form scripts; check them in a browser, especially grid re-render behaviour.
* Rows sharing a Work Title are aggregated for LM / Perimeter / Area.

## Upgrade notes
`bench get-app <repo> --branch <branch> && bench --site <site> migrate` runs the two post-model-sync patches
(`estimate_works_profile`, `estimate_quantity_rules`). Both are idempotent.
