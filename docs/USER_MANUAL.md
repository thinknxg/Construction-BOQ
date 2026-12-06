# thinkNXG Estimate – Windows & Doors Working Manual

For estimators, designers, production planners, QC inspectors and site teams using the Construction-BOQ app
(module **Construction BOQ**) on thinkNXG / thinkNXG ERP v16.

> **Status note.** The logic behind these screens is unit-tested, but the app has not yet been run on a live site by its
> author. Treat the first week as an acceptance test (see `docs/DEPLOYMENT.md`, section 4) and report anything that
> behaves differently from this manual.
> Numbers in the examples are **illustrative only**. No manufacturer's profile data, prices or tolerances ship with the app.

---

## 1. The flow at a glance

```
Estimate ──► Product Design ──► Engineering lists ──► Cost Sheet
   │              (approve)        (cut / glass / hardware)
   ▼
Quotation ──► Sales Order ──► Material shortage ──► Material Request (Purchase)
                   │
                   ▼
   BOM ──► Work Order ──► Job Cards (with cutting / glass / hardware lists)
                              │
Cutting Plan (optimised bars, remnants) ─┘      Fabrication Inspection (QC)
                                                        │
                                  Delivery Note (QC gate) ──► Installation Note (checklist + sign-off)
```
Everything after the Product Design uses standard thinkNXG ERP documents (Quotation, Sales Order, BOM, Work Order, Job Card,
Material Request, Delivery Note, Installation Note). The app adds fields, buttons, checks and a few extra doctypes.

Open **Construction BOQ** from the desk. The workspace has a *Production Dashboard* (number cards and charts) and cards
for Masters, Engineering Reports, Production & QC, Cutting Optimisation and Production Reports.

---

## 2. Roles

| Role | What they can do |
|---|---|
| System Manager, BOQ Manager | Everything, including delete |
| BOQ Estimator | Create and edit, run reports, **cannot delete** |
| Customer (portal user) | See their own orders at `/window_orders` |

Approved Product Designs are locked for everyone. Shop-floor roles are not predefined: add them in *Role Permission Manager* if needed.

---

## 3. One-time setup (do in this order)

### 3.1 BOQ Settings
* **Estimate Quantity Rules**: which Item Groups get an automatic quantity. Shipped defaults: *Fasteners & Gaskets* = Total LM, *Silicone* = Perimeter ÷ 4. A rule has a basis (Total LM, Perimeter, Area, Quantity), a divisor and a multiplier.
* **Default overhead / margin %** are used by Estimates and Cost Sheets.
* **Bar-Unit Profiles Costed By**: for profile Items whose stock UOM is a bar or Nos type. *Whole bars* (default) rounds up and is conservative. *Length used* costs only the fraction of a bar the job needs, for shops that return offcuts to stock. Metre-UOM profiles are unaffected.
* Optional: tick *Require Passed Fabrication Inspection Before Dispatch* to enable the dispatch gate (section 4.11).

### 3.1a Colour / Finish and Surface Treatment
Both are masters in the *Windows & Doors Masters* card. Each has a **Surcharge Type**: *Percent* (a % of the unit's profile cost) or *Amount* (a fixed amount added once per unit). Set them on a Profile, a Product Design and a Product Costing sheet (the sheet takes the design's values by default). On the cost sheet the percent surcharges are added together and applied to profile rows only, and any fixed amounts are added once per unit. Estimate Components can also carry a colour and treatment. Existing free-text surface treatments on Profiles are converted to Surface Treatment records by the migration.

### 3.2 Material Types and Product Categories
*Material Type* (Aluminium, uPVC, Wood…) and *Product Category* (window, door, partition…) are seeded; add your own.

### 3.3 Profile System (the heart of the engineering)
One Profile System per manufacturer series. Open **Profile System** and fill:

| Field | Meaning |
|---|---|
| Material Type, Manufacturer, Series | Identification |
| Frame width (mm), Mullion width (mm) | Face widths used by the drawing and the formulas (default 50) |
| Product Category | Optional. Leave blank if the system suits every category; otherwise Estimate works of other categories do not offer this system's profiles and hardware |
| Glass width / height formula | Glass size in mm; blank means the clear opening |
| **Glass Formulas** | Optional overrides of the two formulas above for one **Opening Type** and/or one **Glass Type** (e.g. a bigger glass bite for sliding sashes, or for double-glazed units). The most specific row wins: opening + glass, then opening only, then glass only, then the system formulas. Two rows cannot cover the same pair |
| **Parameters** | Named numbers for your formulas, e.g. `sash_overlap = 25`. Names: letters, digits, underscore; the names `W H F M T IW IH NC NP CW PW PH CI RI GW GH ML` and the shape variables are reserved |
| **Cutting Rules** | One row per piece to cut (section 5) |
| **Beading and Gasket Rules** | Rules for glass beads and glazing gaskets that follow the glass size (section 5.1) |

### 3.4 Profiles
Each aluminium/uPVC/wood section is a **Profile**: code, material type, profile system, **Stock Item** (a thinkNXG ERP Item),
**stock length (m)** (optional; cutting plans and bar counts ask for it when they need it), saw kerf (mm), cutting allowance (mm), waste factor %, optional cost per metre.

**Creating a Profile from the Item form.** On an Item, tick **Is Profile?**. The *Profile Details* section appears (material type and profile system are required, with the Item Code as the Profile Code; category, stock length, weight, cost and selling rate per metre, cutting allowance, saw kerf, waste %, colour, surface treatment, cross-section image). Saving the Item saves it normally and creates the Profile with the **same code as the Item Code**, links the Profile to the Item (the Profile's Stock Item and the Item's Profile field) and fills the Item's Profile field. Open the Item again and the Profile's details load into the form; saving updates that same Profile, never a second one. Unticking **Is Profile?** creates nothing and leaves an existing Profile in place. The Profile is checked before the Item is written, so a missing material type or system, or a material mismatch, stops the save with no half-created records. Deleting a Profile Item removes its Profile too, unless other Items still use that Profile. Items without the tick, including Items that simply choose a Profile in the Profile field, work as before.

Bulk load: **Profile list ▸ menu ▸ Download Catalogue Template**, fill it (CSV, or the same columns in an Excel `.xlsx` sheet; the first sheet is read), then **Import Catalogue (CSV / Excel)**.
The import checks first and shows errors by line; it only creates/updates when the whole file is valid. Choose what happens when a code already exists: **Update it**, **Skip it** or **Stop with an error**. A code that differs from an existing or earlier one only by case, spaces or punctuation (`FR-1` / `fr 1` / `FR_1`) is always rejected as a duplicate, as are repeats inside the file.
Required columns: `profile_code, material_type, profile_system, stock_length` (the profile system must belong to the material type).

### 3.5 Glass Types
Name, category, thickness, cost and selling rate per m², **wastage %**, processing charge per m², and a **Stock Item**. Glass Types can be bulk loaded the same way as Profiles (**Glass Type list ▸ menu ▸ Import Catalogue**; required columns `glass_type_name, thickness_mm`).

**Build-up (double glazed and laminated units).** A plain glass has no layers. For an insulating or laminated unit, list its **Layers** in order, for example *Pane (6 mm clear) / Spacer / Pane (6 mm clear)*, or *Pane / Interlayer / Pane*.
* A **Pane** layer is a plain Glass Type (it cannot have a build-up itself). Its thickness defaults to that glass's own.
* A **Spacer** layer is an Item bought by the metre. **Set-back** is the distance of the spacer frame from the glass edge; the spacer length per unit is the perimeter of the set-back rectangle.
* An **Interlayer** layer is an Item (PVB, SGP film) bought by the m²: one sheet of the unit size.
* **Build-up Thickness** is filled in for you (sum of the layers); an empty Thickness takes it.
The unit is then ordered as its panes (the Glass Order report lists the component glass types cut to the unit size), and the spacer and film go into the bill of materials and the cost sheet by their Items. Shaped glass (arch, gable, round) is calculated on its bounding rectangle and marked *approximate*: curved edges and spacers are really longer or shorter.

**Edge processing.** Create **Glass Edge Process** records for your own list (seamed, ground, polished and so on): which edges (all, width only, height only), a rate per metre, and optionally a **Service Item** bought by the metre. Choose one in the Glass Type's *Edge Processing*. Every pane of that glass, or of a unit built from it, is processed; a pane's own Glass Type wins over the unit's. The processed length appears in the **Glazing Schedule** with its cost at the rate per metre; with a Service Item it is also a line of the BOM and cost sheet priced from your Price List (use one of the two, not both, or it is counted twice in your own pricing).

### 3.6 Hardware Sets
A Hardware Set belongs to a Profile System and an Opening Type; each row is an Item with a quantity formula
(for example `2` per panel, or `NC`). Classify hardware, gasket and accessory Items with the Item field
*Window / Door Component*.

**Importing from a file.** Hardware, gaskets, accessories, Hardware Sets and cutting rules can be loaded from CSV or Excel (first sheet), checked first and imported all-or-nothing, like the Profile catalogue. Each list has the menu item and a template download:
* **Item list ▸ Import Hardware / Gaskets / Accessories**: columns `item_code, item_name, component_type` (Hardware, Gasket, Accessory or Consumable), optional `item_group, stock_uom, description`. A *new* item needs item group and UOM; an existing item only has its name, type and description updated.
* **Hardware Set list ▸ Import Hardware Sets**: one row per set item: `set_name, profile_system, opening_type, item_code`, optional `qty_formula` (default 1). Rows with the same set name form one set; they must agree on system and opening type. Updating a set replaces its items. Only one enabled set may cover a system and opening type.
* **Cutting Rule Template list ▸ Import Cutting Rules**: one row per rule: `template_name, scope, piece, profile, length_formula`, optional `material_type, opening_type, component_type, qty_formula, angle_1, angle_2, joint_type`. Rows with the same template name form one template. Formulas are checked for syntax here; the Profile System checks them in full when you apply the template.
* **Item Price list ▸ Import Supplier Prices**: pick the **Price List**, then upload `item_code, rate`, optional `uom, valid_from, valid_upto, supplier, min_qty`. Dates are YYYY-MM-DD or DD/MM/YYYY (day first). A price is identified by item + UOM + valid-from date; an existing one follows the chosen policy (update / skip / stop).

For all of them, names that differ only by spacing or punctuation (`HN-1` / `hn 1`) are always rejected as duplicates.

**Opening Type attributes.** Besides the drawing symbol, an Opening Type can have a description, a *Meant For Product Category*, **Requires Direction**, and minimum / maximum panel width and height in mm (0 = no limit). The Product Design shows a warning when it is saved and **Approve is blocked** while a panel breaks a rule (too small / too large, direction missing, wrong category). Existing designs that use a sliding or hinged type without a direction must have one chosen before they can be approved.

### 3.7 Colours and Price Lists
*Colour*: name, code, **profile surcharge %**. Price rates come from standard **Price Lists / Item Prices** for profiles,
glass and hardware. Valuation Rate is never used.

### 3.8 Pricing, fabrication and cutting-rule masters
* **Window Pricing Rule**: one per price tier (**Dealer, Contractor, Retail**). It names the **Price List** for that tier, optionally a Material Type and Product Category it applies to (the most specific rule wins), and the percentages: extra wastage, overhead, margin, discount, tax/VAT, plus installation (rate per m² and/or a fixed amount per unit). Nothing is pre-filled: enter your own values.
* **Fabrication Rule**: extra shop cost per unit on a basis of **Per Unit**, **Per m² Area**, **Per m Perimeter** or **Per Panel** (optionally only the panels of one Opening Type), for a Material Type / Product Category or for all.
* **Cutting Rule Template**: a reusable set of cutting rules. **Apply to Profile System** copies the rules into a system (optionally replacing its own); the system checks the formulas and that each profile belongs to it.

### 3.9 Production masters
* **Workstation** (standard thinkNXG ERP; give it an hour rate, used for labour cost) and **Operation** (the 16 fabrication stages are seeded).
* **Manufacturing Settings**: default WIP and Finished Goods warehouses (needed to create Work Orders).
* **Fabrication Route**: for a Material Type (and optionally a Product Category) list the Operations, Workstation and minutes per unit. A category-specific route wins over a general one.
* **QC Checklist Template**: a standard one is seeded; **review its tolerances** (they are starting values, not a standard).

---

## 4. Everyday work

### 4.1 Estimate
1. **New Estimate**: customer/lead, project title.
2. Optional: pick a **Works Profile Template** to load works, components, Item Group rates, Colour rates and the standard **Labour / Transport rates** (confirm the replace prompt). Template works can carry a **Product Design** (Approved designs only; picking one fills empty size, category, material and system), which the Estimate then receives. The works grid shows the design drawing as a 32 px thumbnail (the profile image when there is no design) with a larger popup on hover. A template is copied; changing the Estimate never changes the template, and other estimates are never touched.
3. **Works** table: Work Title, width, height (cm), quantity. The app computes **Total LM** = ((W×Qty)+(H×Qty))÷100 and **Perimeter** = 2×(W+H)÷100 per item (example: W 120, H 100, Qty 5 → Total LM 11.00, Perimeter 4.40). Each row also shows **Unit Rate** (Net Amount ÷ Qty), **Amount** (the work's Net Amount) and a **Status** you set (Draft, Quoted, Approved, In Production, Completed, Cancelled). The image column shows a 32 px thumbnail: the row's **Product Design drawing** when a Product Design is selected, otherwise the Work Title's profile image. Hover for a larger popup; it closes when the cursor leaves.
4. **Components** are shown grouped by Work Title. Click a work row to highlight its section; use **Add Component** inside the section. It opens a paged, searchable item list (use % as wildcard, click a column header to sort): tick any number of items or set a Qty, optionally pick one Colour for all of them, then **Add Selected**. Selections are kept while you change page or search. If the work has a Product Category, Material Type or Profile System, a tick box **Only items suitable for this work** (on by default) hides profiles and hardware that belong to other materials, systems or categories; glass, gaskets, silicone, fasteners and other items are always offered. The same restriction applies to the Item field of the components grid. The same **Bulk Selection** picker is on the Works Profile Template components table (choose the Work Title, tick the items, **Add Selected**).
5. **Item Group Rates** table: one rate per Item Group for this project. Components take that rate automatically. If you type a rate on a component yourself it is flagged manual and is never overwritten. Use **Add Missing Item Group Rates** to list groups still without a rate.
6. **Colour-wise Rates (this project)** table, the same idea for colours: a rate per Colour. A component with that colour takes it as its Colour Amount (it beats the Colour master Default Estimate Amount, which is only the starting value when the project has no rate). Editing a project Colour Rate updates every component of that colour that was not hand-priced; an amount you type on a component is kept.
   **Project Rates: Labour & Transport**: the two rates under the Works table. A template can supply them as defaults; change them here for *this project only* and every row of the Works table takes the new rate at once. You can still edit a single row afterwards, and that edit stays until you change the project rate again. Rows added later start at the project rate.
7. **Bulk selection** (Components by Work Title): tick the checkbox of each component, the header checkbox for a whole Work Title, or *Select all*. The bar that appears offers **Set Colour**, **Set Qty** (skips auto-quantity rows), **Move to Work Title**, **Reset to Project Rates** (clears manual flags and re-applies Item Group and Colour rates) and **Delete**.
8. **Auto quantity**: components whose Item Group has a rule (Fasteners & Gaskets, Silicone by default) get their quantity from the work's Total LM / Perimeter and are **recalculated on every save**, so a typed quantity on such a row is overwritten. To change it, change the rule in BOQ Settings or move the item to an Item Group without a rule.
9. **Costing Prices** (Create menu, shown when a work has a Product Design): pick a price tier (Dealer / Contractor / Retail). For every work with a Product Design the newest Product Costing sheet of that tier is found, and its **Net Price per unit** (after discount, before tax) is stored in the row as *Costing Price*. With **Use as the unit rate** ticked the row's *Use Costing Rate* box is set: Net Amount = Costing Price x Qty and Unit Rate becomes the cost sheet price (untick the box in the row to go back to the built-up amount). Without it nothing changes except the **Variance %** column (built-up unit rate compared with the cost sheet price). Works without a cost sheet for that tier, and sheets calculated on an older design revision, are listed. On save, rows that keep their built-up rate but differ by more than **BOQ Settings ▸ Estimate vs Costing Warning %** (default 10; 0 = off) get a warning. A Quotation made from the Estimate uses the Costing Price as the item rate for rows that use it; other rows are quoted as before.
10. **Save as Works Profile Template** (button) turns a good Estimate into a reusable template, including its Labour / Transport rates and Colour rates.
11. Totals: material + labour + transport + misc, then overhead % and profit % per work, giving the grand total.

### 4.2 Product Design (the drawing)
1. **New Product Design**: title, Material Type, Profile System, Product Category, **overall width and height in cm**.
2. **Quick Layout**: number of columns (vertical mullions between) and rows (transoms within each column), and one opening type for all panels. Then edit individual panels: opening type (Fixed, Sliding, Casement, Tilt and Turn…), direction, glass type, and (optionally) manual column widths / panel heights. Blank sizes are shared equally.
3. The drawing refreshes (use **Refresh Drawing**) with opening symbols (the apex points to the hinge side) and dimensions. If the sizes do not add up, a message tells you to check the dimensions.
4. **Approve** locks the layout. To change it later use **Create New Revision**: a new Draft is created and the old revision becomes Obsolete.
5. Link the design to an Estimate Work (field *Product Design* on the work row). Print it with the **Product Design Drawing** print format.

**Editing on the drawing (Draft designs).** Drag a mullion or transom with the mouse: the two panels next to it trade size (snapped to 0.5 cm, never below 5 cm) and everything else stays. Click a panel to change its opening type, direction, glass type, hardware set, handle and lock, or to **Split…** it vertically (side by side, adds mullions) or horizontally (one above the other, adds transoms) into 2 to 8 parts. Parts can be split again (up to 4 levels), and **Remove the split of the parent** puts the panel back. The same data is in the *Panels* and *Sub Panels* tables: a sub panel's **Part** is 1, 2 ... (2.1, 2.2 for a part of part 2) and its Size is the width (vertical split) or height (horizontal split). The drawing reference of a part is e.g. C1R2.1. Approved designs cannot be edited; create a new revision.

**Per product settings.** *Colour / Finish* (a Colour record; a hex code such as #8b5a2b tints the drawing and its surcharge feeds the cost sheet), *Default Glass Type*, *Default Handle* and *Default Lock*. Every panel without its own glass takes the default; movable panels without their own handle or lock take the defaults. A panel's *Hardware Set (override)* replaces the set that matches its opening type. Handle and lock are added to the Hardware Schedule on top of the set, so keep handles and locks out of the Hardware Set when you use them here (or the item is counted twice).

**Shaped frames.** *Frame Shape* offers Rectangle, Arch Top, Gable Top, Raked Top and Round. Enter the *Rise* (cm) for the first three; the shaped panel can have its own opening and glass type (*Shape Panel Opening / Glass Type*).
* **Arch Top**: a segmental arch above a springing transom; rise at most half the inner width (a semicircle).
* **Gable Top**: a triangle above a springing transom, apex in the middle (house shape). **Raked Top**: one sloping side (choose the *Higher Side*). The rise is the height of the sloping part; the panels below it use the remaining height.
* **Round**: one panel in a ring frame, round or oval depending on the width and height. There is no grid: the Columns and Panels tables are not used.
A full triangle or trapezium frame (no rectangle below the slope) is not built.

Cutting rules get variables for these shapes, all in mm: **RISE**; **ARCL** (inner arc), **ARCO** (outer frame arc) for an arch; **SLOPE** and **SLOPEO** (inner and outer length of ONE sloping edge; a gable has two, so use quantity 2) and **SANG** (slope angle in degrees, for the mitre) for gable / raked; **ELLO** and **ELLI** (outer and inner perimeter) for round. A rule's *Frame Shape* limits it to designs of that shape, so one Profile System holds the straight top piece (Rectangle) next to the curved or sloping one. Shaped glass is cut from a rectangle: the Glass list orders and costs the bounding size and shows the true area as *net area*. Bending or rolling curved profiles is not modelled: they are lengths in the cutting list. The cost sheet's area for fabrication and installation rules is the real outline area of the shape.

**Combination units.** Set *Design Type* to Combination, add the Approved single designs under *Units* (with *Repeat* for the same design several times), choose Horizontal (side by side on a common sill) or Vertical (stacked, left aligned), the *Coupler Profile* and the *Coupler Width*. The width and height come from the units and a coupler of the shorter neighbour's length is added per joint. Cutting, glass and hardware lists of the units are combined (references read U2:C1R1) and the cost sheet follows. A combination cannot contain another combination, and all units must be of the combination's material type.

**Mullion length in rules.** A mullion rule can use **ML** (the length of that mullion). Nested mullions are shorter than the inner height, so rules for designs with nested splits should use ML instead of IH.

### 4.3 Engineering lists
From a Product Design or an Estimate: **Engineering** menu →
* *Profile Cutting List*: piece, length (mm), quantity, angles, joint type, panel references.
* *Glass Cutting List*: panel, glass type, width × height (mm), area.
* *Hardware Schedule*: items and quantities per opening.
* *Glazing Schedule*: panes (with the component glass types of a double-glazed or laminated unit), spacer bars, interlayer film, edge processing (length and cost) and gaskets. Rows marked *Approx.* are curved or sloping glass worked out on the bounding rectangle.
* *Profile Consumption*: cut length + kerf + allowance, plus waste %, and **indicative** bars. (Real bar nesting is the Cutting Plan.)

The **Glass Order** report (workspace ▸ Engineering Reports) lists panes grouped by Glass Type and size for an Estimate, a Sales Order or one Product Design. Each type has a total row: net area, the Glass Type's wastage %, the **order area**, the processing charge (net area × processing charge per m²) and the supplier. Panels with no Glass Type are listed last so they can be fixed before ordering.

For an Estimate the quantities are multiplied by each Work's quantity.

**Apply Engineering Quantities** (Estimate ▸ Engineering). For every Work with a Product Design, the bill of materials of one unit (profiles in metres or bars, glass or its panes, hardware, beading, gaskets, spacers, film, edge Items) times the Work quantity becomes Estimate components. Optionally choose a **Price List** to fill the rate of added rows (items with no price are listed); without one a row takes its Item Group rate. Rows made by this step are marked *From Engineering*: a second run updates them, removes the ones no longer needed (tick box) and the automatic glass and Fasteners / Silicone rules leave their quantity alone. Rows you typed are never changed, even for the same Item; they are listed so you can delete one if it is now a duplicate. The step does not save: check the rows, then Save. The quantities are totals for the Work row (already multiplied by its quantity), the same way the Total LM based rules work. A work title used with two different Product Designs is refused.

### 4.4 Cost Sheet
Product Design ▸ **Engineering ▸ New Cost Sheet**: choose a **Price Tier** (or a **Pricing Rule**) and optional **Colour** and units; the rule fills the Price List, wastage, overhead, margin, discount, tax and installation values, which you can still edit. Save, then **Calculate**.
Material is priced from the Price List (fallback: the Profile's cost per metre). The colour surcharge applies to profile rows only. Labour = route minutes × Workstation hour rate. The sheet is split into **material, wastage, coating, labour, fabrication, installation, overhead, margin, discount and tax**:

| Part | How it is worked out |
|---|---|
| Material | Price List rate (or Profile cost per metre) × BOM quantity |
| Wastage | Extra wastage % × material (keep 0 if Profile / Glass wastage is already in the quantities) |
| Coating | Colour surcharge % × profile rows |
| Labour | Route minutes × Workstation hour rate |
| Fabrication | Sum of the matching Fabrication Rules |
| Installation | Area (m²) × rate per m² + fixed amount per unit |
| Overhead | % of everything above |
| Margin | % of the cost (after overhead) |
| Discount | % of the price before discount |
| Tax | % of the discounted price; the unit selling price includes it |

Print with **Product Costing Sheet**.
If an item has no rate, the message lists exactly which items to price.

### 4.5 BOM
Estimate ▸ **Production ▸ Create BOMs** creates one **draft BOM per Work** that has an **Approved** design, for one unit, with profiles, glass and hardware converted to each Item's stock UOM and the operations of the matching Fabrication Route.
Review and **submit** the BOM (Work Orders need a submitted BOM). Profile/glass UOMs must be metre or bar/Nos (profiles), square metre or Nos (glass), Nos (hardware); otherwise the message says which item to fix.

### 4.6 Cutting Plan (bar nesting)
1. Estimate ▸ **Production ▸ New Cutting Plan** (or create one for a Product Design with a unit count).
2. Set *End trim per bar* and *Minimum reusable offcut*, keep *Use Available Remnants* ticked, **Save**, then **Generate Plan**.
3. Read the result: new stock bars, remnant bars used, utilisation %, reusable and scrap metres, and each bar's pieces.
4. **Actions ▸ Release** consumes the remnants used and records the reusable offcuts as new **Profile Remnants**. **Actions ▸ Cancel Plan** reverses it (not possible if a remnant it created has already been used).
5. **Export** menu: *Generic CSV*, *Saw List (text)*, *JSON*, and every **Machine Format** you have defined (below). Print with **Cutting Plan Sheet**.

**How good is the plan?** The quick optimiser is a heuristic. The plan shows **Fewest Possible New Bars** (a mathematical lower bound) and whether the bar count is **proven optimal**:
* When the heuristic plan meets the bound, it is proven.
* Otherwise, with *Search for the Fewest Bars* ticked (default), a branch-and-bound search runs on each profile of up to 60 pieces. If it finishes it either finds a plan with fewer bars or proves none exists; if it runs out of its search budget, the heuristic plan stays and the note lists the profiles that are not proven.
* "Optimal" means the fewest new bars. Among plans with that many bars the offcuts are not optimised, and there is no linear-programming solver.

**Machine Formats (Elumatec, Schirmer, Emmegi and similar).** No vendor format is built in: each machine's format must come from its own specification. Open **Machine Format ▸ New**, type each line of the file as a template (header, per profile, per bar, per piece, end lines, footer) using fields in braces such as `{length_mm:.1f}`, `{angle_1:.0f}`, `{bar_no:03d}`, choose the line ending (LF / CRLF), decimal separator and file extension. The format then appears in the Cutting Plan **Export** menu. A format is made **For** either a *Profile Cutting Plan* or a *Glass Cutting Plan* (the form then shows the matching line templates). Glass formats describe each sheet (`{sheet_no}`, `{glass_type}`, `{sheet_width_mm}`, `{sheet_height_mm}`, `{source}`) and each pane on it (`{x_mm}`, `{y_mm}` from the sheet's top-left corner, `{width_mm}`, `{height_mm}`, `{rotated}`, `{label}`), and appear in the Glass Cutting Plan **Export** menu. Test the first file on the machine with one bar or sheet before a production run; templates are checked for unknown fields when you save. Machine formats that are not plain text lines (binary, or needing calculated checksums) cannot be described this way.

### 4.6a Glass Cutting Plan (sheet nesting)
1. Give each Glass Type its stock **Sheet Width / Height** (and untick *Panes May Be Rotated* for patterned or coated glass).
2. **Glass Cutting Plan ▸ New**: choose an Estimate (all works x quantity) or a Product Design with units; set the **edge trim** and the **gap between panes**; **Save**, then **Generate Layout**.
3. The panes of each Glass Type (the component glass of double-glazed units, cut to size) are packed onto sheets with guillotine cuts. The result lists every sheet, its panes, utilisation and largest offcut, with **Fewest Possible by Area** for comparison. **Show Sheets** draws every sheet; **Download CSV** gives every pane position.
4. This is a heuristic (the best of several orderings and cut rules), not a proven optimum. Curved or sloping glass is nested on its bounding rectangle.
5. **Glass offcuts.** With *Use Available Glass Remnants* ticked (default) the offcuts (**Glass Remnant** records) are filled first, smallest first, then new stock sheets. For every sheet the largest leftover rectangle is kept if both its sides reach *Minimum Reusable Offcut*; only that one rectangle per sheet is kept, not every leftover piece. **Actions ▸ Release** consumes the remnants used and registers the reusable leftovers as new Glass Remnants; **Cancel Plan** reverses it (not possible if a remnant the plan created has already been used). A released plan cannot be edited.

### 4.6b Offcuts and scrap back to stock
In **BOQ Settings ▸ Offcuts and Scrap Back to Stock** tick *Draft a Stock Entry when a Cutting Plan is Released* and choose the **Offcut Warehouse** (and optionally a **Scrap Warehouse**). Releasing a Cutting Plan or a Glass Cutting Plan then creates a **draft Material Receipt**:
* usable offcuts of the new bars / sheets go to the Offcut Warehouse at the Item's valuation rate (or last purchase rate);
* the rest of the unused bar or sheet goes to the Scrap Warehouse as scrap at zero value (skipped when no scrap warehouse is set).
Quantities are in the Item's stock UOM: **metres** for profiles, **m²** for glass. An Item with another UOM, or a Profile or Glass Type with no Stock Item, is listed and not posted; nothing is guessed. Only bars and sheets bought new are returned: a remnant is not in the Stock Ledger, so its leftover is not posted again. The entry is a **draft** so accounts can check it; it assumes the full bars and sheets were issued to the job. Cancelling the plan deletes a draft entry; if it has been submitted, cancel the Stock Entry first. Remnant records (Profile / Glass Remnant) work with or without this setting: they remain a planning list, not stock.

### 4.7 Quotation and Sales Order
Quotation is created from the Estimate (one line per work, with its Product Design). Print with **Window Quotation** to include each drawing. Convert to a Sales Order in the normal way; the design carries across. Review the quotation rate logic with your accountant: it uses the work's material price.

### 4.8 Procurement
On the Estimate or Sales Order: **Production ▸ Material Shortage** shows requirement vs. stock plus open Purchase Orders; **Material Request for Shortage** creates a draft *Purchase* Material Request for what is still missing. If an Estimate has a Cutting Plan, its stock-bar count is used for profiles. Reservations for other orders are not deducted.

### 4.9 Work Orders and Job Cards
1. Sales Order (submitted) ▸ **Production ▸ Create Work Orders**: one per design-linked line, needing a submitted BOM and the Manufacturing Settings warehouses. Lines it cannot process are listed with the reason.
2. Submit the Work Order and create Job Cards the standard thinkNXG ERP way.
3. A Job Card for *Profile Cutting* shows the **cutting list**, *Hardware Installation* the **hardware list**, *Glass Installation / Glazing* the **glass list**, scaled to the card quantity (field *Fabrication Instructions*).

**Time tracking.** The report **Operation Time Tracking** (workspace ▸ Production) compares the time logged on Job Cards with the planned time of the Fabrication Route. Choose a period and group by Operation, Workstation, Employee, Work Order, Product Design, Day or Month. A card worked by several people is split by time log: each log's planned time is the card's planned minutes per unit x the quantity that log completed. Efficiency is planned divided by actual (100% on plan, above is faster; below 80% is shown red). The cards show actual and planned hours, the difference, and the Job Cards that have no time logged yet. Only cards with logs inside the period count; planned time needs the Job Card's Expected Time, which comes from the BOM operation times.

### 4.10 Quality inspection
Job Card ▸ **Quality ▸ Create Inspection**: the checklist is filled from the QC template. For *Measurement* checks the expected size comes from the design (width, height in mm; diagonal difference 0); enter the **actual** and the result (Pass/Fail) is set against the tolerance. Pass/fail checks you tick. A failed check needs a corrective action. Overall status becomes **Passed** or **Failed**. **Reload Checklist** rebuilds readings. Print with **Fabrication Inspection Report**.

### 4.11 Dispatch and installation
* With the gate switched on, a **Delivery Note** cannot be submitted unless each Work Order of its lines has a Passed inspection and no Failed one.
* **Installation Note**: the checklist (frame level, fixing, sealant, hardware, glass, drainage, site cleaned) is pre-filled. It cannot be submitted until every check is *Pass* or *Not Applicable* and the **customer sign-off name and date** are entered.

### 4.11a Quotation from an Estimate or a Product Costing sheet
Costing can start from either source. From an **Estimate**, *Create ▸ Quotation* quotes each works row: its cost sheet price if the row uses it, otherwise the Estimate's own price, and if the Estimate has no price for that row but a cost sheet exists, the cost sheet price. From a calculated **Product Costing** sheet, *Create ▸ Quotation* makes a one-line quotation at the sheet's Net Price per unit and its quantity; pick the customer on the Quotation. Either quotation carries the Product Design, so Sales Order, Work Order, cutting and dispatch work the same from both.

### 4.12 Customer portal
A customer user (a Contact of the Customer with a portal User) opens **My Window & Door Orders**: progress for each order (confirmed, in production, ready for dispatch, delivered, installed) and the approved drawings.

**Drawing sign-off.** Under each approved drawing the customer types their full name and presses *Approve Drawing*, or *Request Changes* with a comment. Each decision is saved as a **Drawing Approval** (workspace, Cutting Optimisation card) with the portal user, date and time, and the drawing version. Records cannot be edited. If the Product Design changes afterwards, the portal shows "Drawing revised, please review again" and asks for a new sign-off. Staff cannot sign for a customer. A typed-name sign-off records the customer's acceptance; it is not a qualified electronic signature.

### 4.13 Reports and dashboard
* **Production Status**: Work Orders with a design, progress, Job Cards done, failed QC, delayed.
* **Fabrication Quality Summary**: inspections and rejection % per design.
* **Estimate Pipeline**: Estimate → quotations → sales orders → work orders → delivery notes.
* The workspace cards: draft cutting plans, failed/open inspections, available remnants, approved designs.

---

## 5. Writing cutting rules (Profile System ▸ Cutting Rules)

Each rule row: **scope**, **component type** (Outer Frame, Sash, Mullion, Transom, Beading, Reinforcement…), **piece name**, **profile**, **quantity formula**, **length formula** (mm), two **angles** and a **joint type** (Mitre, Butt, Mechanical, Welded). Panel rules can be limited to one **opening type**.

| Scope | Runs | Extra variables |
|---|---|---|
| Product | once per product | – |
| Mullion | once per vertical mullion | – |
| Transom | once per transom | `CW` (column clear width) |
| Panel | once per panel (optionally one opening type) | `PW PH` (clear panel size), `CW`, `CI` (column no.), `RI` (row no.) |

Variables available everywhere (mm unless stated): `W H` overall, `F` frame face, `M` mullion face, `T` transom face, `IW IH` inner area, `NC` columns, `NP` panels, plus your Profile System parameters.
Operators: `+ − × ÷ ( )` written as `+ - * /`, and the functions `min max abs round ceil floor`. No text, no attributes.
Illustrative rules (adapt to your system):

| Scope | Piece | Qty | Length |
|---|---|---|---|
| Product | Frame top / bottom | `2` | `W` (mitre 45/45) |
| Product | Frame sides | `2` | `H` (mitre 45/45) |
| Mullion | Mullion | `1` | `IH` |
| Transom | Transom | `1` | `CW` |
| Panel (Sliding) | Sash vertical | `2` | `PH - sash_overlap` |

Invalid formulas are rejected when you save the Profile System, with the name of the bad variable.

Panel rules (and Hardware Set quantities) also get `GW` and `GH`: the glass size in mm from the system's glass formulas. Beading and gaskets should follow the glass, not the opening, so use these. The glass formulas themselves cannot use `GW` / `GH`.

### 5.1 Beading and gasket rules (Profile System ▸ Beading and Gasket Rules)
Two rule types of their own, applied to every rectangular panel from its glass size:

| Field | Meaning |
|---|---|
| Rule Type | **Beading**: pieces go into the cutting list (component *Beading*, with the angles and joint). **Gasket**: a length in metres per gasket Item |
| Beading Profile / Gasket Item | The Profile (must belong to this system) or the Item bought by the metre |
| Sides | All sides = 2 widths + 2 heights; or only the width sides, or only the height sides |
| Length Adjust (mm) | Added to each side of the glass (negative to shorten; beading usually sits slightly inside or outside the glass edge) |
| Multiplier | 2 for a gasket on both faces of the glass; a whole number for beading |
| Gasket Waste % | Added to the gasket length |
| Frame Shape, Only for Opening | Limit the rule to one shape or one opening type |

Gaskets add to the BOM, the Estimate quantities and the cost sheet by Item. **Curved or sloping panels (arch, gable, raked, round) are skipped** by these rules, because their sides are not straight: the report says which panels were skipped. Model their beading and gasket with ordinary cutting rules using `ARCL`, `SLOPE`, `ELLI`. Beading and gaskets can still be written as ordinary cutting rules if you prefer; the two ways can be mixed. No rule data for any manufacturer ships with the app.

---

## 6. Messages you may meet

| Message | What to do |
|---|---|
| "Cannot create the BOM… Profile X has no Stock Item" | Link the Profile to a thinkNXG ERP Item; check the Item's stock UOM |
| "unsupported UOM" | Use metre or bar/Nos for profiles, m²/Nos for glass, Nos for hardware |
| "Product Design … must be Approved before production" | Approve it (or create a revision) |
| "Set a Stock Length on Profile…" | Fill *stock length (m)* on the Profile |
| "A … mm piece does not fit a … mm stock bar" | Cutting length longer than the bar: check the rule or stock length |
| "No rate in Price List… for: items" | Add Item Prices (or Profile cost per metre) |
| "No Fabrication Route…" (warning) | BOM / cost sheet continue without operations / labour; create a route |
| "no submitted BOM for design…" | Submit the BOM created from the Estimate |
| "Set the default WIP and Finished Goods warehouses" | Manufacturing Settings |
| "Dispatch blocked by quality checks" | Pass the listed Work Orders' inspections (or switch the gate off in BOQ Settings) |
| "Installation cannot be submitted" | Complete every check and the sign-off name/date |
| Layout "not valid yet" | Panel sizes exceed the overall size; fix columns/rows |

---

## 7. Good habits
* Approve a design only when it is final; use revisions for changes.
* Keep Item Group rates up to date per project before quoting.
* Generate and release a Cutting Plan **before** raising the Material Request, so purchases match real bars.
* Review seeded QC tolerances and e-mail templates before first use.
* Back up before every `bench migrate`.

## 8. Glossary
**LM** linear metres of frame. **Perimeter** 2×(W+H) in metres. **Mullion / Transom** vertical / horizontal divider. **Panel** one glazed or sliding cell. **Remnant** reusable offcut kept for later plans. **Kerf** material lost to the saw cut. **Route** the ordered operations and workstations for a material type. **Revision** a numbered version of a Product Design.

## Profile on Items
Open an **Item** and use the **Profile** section to link it to a Profile (many Items can share one Profile). To make a new Profile while creating the Item, type its name in the Profile field and choose **Create a new Profile**: a quick-entry form (code, material, system, category, stock length) opens and the new Profile is filled in on the Item automatically. The Item list can be filtered by Profile. Profiles are unique by name (case-insensitive) and cannot be deleted while Items use them; disable them instead. In an Estimate, the *Add Component* dialog has a Profile filter and column, and each component keeps the Profile of its Item.

## Default Finished Item on a Product Design
Each Product Design has a **Default Finished Item** (the sellable Item it produces, e.g. "Sliding Window"). Choosing the design on an Estimate Work fills an empty **Work Title** with it, and **Create BOM** (on the Estimate, or on an Approved design) builds the draft BOM for that Item. A Work Title typed by hand always wins.
