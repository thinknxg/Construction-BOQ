# thinkNXG Estimate: Demo Working Manual

A guided walk through the demo project, from Estimate to Installation. Follow it in order, or jump to a step. Every step says what to open, what you should see, and what to try.

The demo is a fabrication business (aluminium, glass and hardware) that quotes, builds, delivers and installs windows, glass partitions and a curtain wall for a commercial building in Kochi. All amounts are in INR.

Document numbers that come from a naming series (Product Design, Work Order, Job Card, Inspection, Delivery Note, Installation Note) differ from site to site. Names starting `DEMO-` are fixed. Find the others by searching their list for the title or the Sales Order shown here. The figures below are from one load of the demo; yours should match them.

---

## 1. Load the demo and sign in

1. Use a test or demo site (a site with the setup wizard completed).
2. Open **BOQ Settings** (System Manager). Click **Demo Data > Load Demo Data** and confirm. It runs in the background and takes several minutes; a message appears when it finishes.
3. Click **Demo Data > Validate Demo Data**. The result should read `69 passed, 0 failed`.
4. Everything belongs to the Company **NXG Demo Fabricators** (abbreviation NDF). If you work in several Companies, select this one.

Shell users: see `docs/DEMO_DATA.md`.

## 2. The cast

| Item | Value |
|---|---|
| Main customer | ABC Infrastructure Pvt Ltd, Kochi, Kerala |
| Other customers | Skyline Developers, Greenfield Constructions |
| Master project | **DEMO-PRJ-001** NXG Commercial Office Complex, 1,200 m2 (aluminium, glass, hardware) |
| Small projects | DEMO-PRJ-002 Skyline Retail Fit-out, DEMO-PRJ-003 Greenfield Villa Windows |
| Estimates | DEMO-EST-001 Aluminium Windows, -002 Glass Partitions, -003 Curtain Wall (main project); -004 and -005 on the small projects |
| Quotations / Sales Orders | DEMO-QT-001 to -003, DEMO-SO-001 to -003 |
| Colours | White, Black, Grey, Bronze, Natural Anodised, Custom |

## 3. The walk-through

### Step 1. Estimate

Open **Estimate** and search `DEMO-EST`.

- **DEMO-EST-001** (grand total 978,553.92). Works: sliding window, casement window, aluminium door, fixed window. It uses the template *DEMO Aluminium Windows* and the colour Bronze. Open the Components view: each component line carries its Item, its Profile, a quantity, a rate and a colour amount.
- **DEMO-EST-002** Glass Partitions (754,851.68), colour Natural Anodised.
- **DEMO-EST-003** Curtain Wall (194,618.28), colour Grey.

Colour is the only colour setting: the amount per metre of coated profile comes from the colour rates, with no separate variant.

Try: change the colour on the aluminium lines of EST-001 and watch the totals recalculate.

### Step 2. Product Design (approval)

Open **Product Design** and search `DEMO-DSN`.

| Design | Size (cm) | Colour | Status |
|---|---|---|---|
| DEMO-DSN-001 Sliding Window | 180 x 150 | Bronze | Approved |
| DEMO-DSN-002 Casement Window | 120 x 120 | White | Approved |
| DEMO-DSN-003 Glass Partition | 240 x 270 | Natural Anodised | Approved |
| DEMO-DSN-004 Curtain Wall Section | 150 x 360 | Grey | Approved |
| DEMO-DSN-005 Fixed Window | 150 x 120 | White | Draft (pending approval) |

Each design has a Default Finished Item, which fills the Work Title and the BOM item. Approved designs are locked. Signed **Drawing Approvals** exist for the approved designs.

Try: open DEMO-DSN-005 (Draft). A BOM cannot be created from it until it is approved.

### Step 3. Engineering lists

Open **Engineering Document** and search `DEMO-ENG`. There are 12: a Cutting List, a Glass List and a Hardware List for each approved design (for example `DEMO-ENG-SLD-CUT`, `-SLD-GLS`, `-SLD-HW`), all on DEMO-PRJ-001, each with its list file attached and an approved status.

On a Product Design, the Engineering section shows the same lists computed live: cutting pieces per profile, glass sizes, hardware per opening.

### Step 4. Cost sheets

Open **Product Costing**. There is one per approved design, built from real quantities and prices:

| Design | Unit price (INR) | Quantity | Total price |
|---|---|---|---|
| Sliding Window | 31,122.44 | 24 | 746,938.56 |
| Casement Window | 19,742.51 | 16 | 315,880.16 |
| Glass Partition | 43,139.90 | 20 | 862,798.00 |
| Curtain Wall Section | 57,412.39 | 4 | 229,649.56 |

Each sheet shows material, colour surcharge, labour, wastage, fabrication, installation, overhead, margin, discount and tax (18% GST). Click **Calculate** to recompute.

### Step 5. Quotation

Open **Quotation** and search `DEMO-QT`.

- DEMO-QT-001 (1,433,196.18), DEMO-QT-002 (969,723.06), DEMO-QT-003 (222,760.08). Each references its Estimate, carries GST and payment and delivery terms, and has status Ordered.
- QT-001 and QT-003 include a discount.

### Step 6. Sales Order

Open **Sales Order** and search `DEMO-SO`.

- **DEMO-SO-001** (customer PO ABC/PO/2026/0412): 12 + 12 sliding windows (floors 1-2 and 3-4), 16 casement windows, 4 aluminium doors, 8 fixed windows.
- **DEMO-SO-002**: 20 glass partitions and 6 frameless glass doors.
- **DEMO-SO-003**: 2 + 2 curtain wall sections (Phase A and Phase B).

All three are To Deliver and Bill. The grand totals equal their Quotations.

### Step 7. Material shortage and Material Request

Open **Material Request** and search `DEMO MR`.

| Request | For | Purchase status |
|---|---|---|
| MAT-MR-2026-00001 | DEMO-SO-001 | Received |
| MAT-MR-2026-00002 | DEMO-SO-002 | Received |
| MAT-MR-2026-00003 | DEMO-SO-003 | Received |
| MAT-MR-2026-00004 | DEMO-EST-004 | Ordered |
| MAT-MR-2026-00005 | DEMO-EST-005 | Pending |

The first request lists 16 materials, such as 57.69 m of 50 mm frame, 18.81 m2 of 8 mm toughened glass, 64.05 m of EPDM gasket and 18 locks. Each line description shows required, available and shortage. Purchase Orders are split per supplier; received requests have Purchase Receipts.

Try: on a Sales Order, open the shortage report (Procurement) and compare with the request.

### Step 8. BOM and Work Orders

- **BOM**: four submitted BOMs, `BOM-DEMO-FG-SLD-WIN-001`, `-CSM-WIN-001`, `-GLS-PART-001` and `-CW-SEC-001`. Each lists the profiles, glass, hardware and gaskets for one unit, with six operations.
- **Work Order**: six, one per Sales Order line that has a design.

| Work Order for | Qty | Produced | Status |
|---|---|---|---|
| Sliding window, SO-001 (first) | 12 | 11 | Completed |
| Sliding window, SO-001 (second) | 12 | 0 | In Process |
| Casement window, SO-001 | 16 | 0 | In Process |
| Glass partition, SO-002 | 20 | 20 | Completed |
| Curtain wall, SO-003 (first) | 2 | 2 | Completed |
| Curtain wall, SO-003 (second) | 2 | 0 | Draft (planned) |

### Step 9. Job Cards

Open **Job Card** and filter by one of the Work Orders. Each submitted Work Order has six cards: Profile Cutting, Glass Processing, Hardware Preparation, Frame Assembly, Glass Installation, Final Fabrication.

- Completed Work Orders have all cards Completed, with an employee and time log. On the first sliding Work Order, Final Fabrication shows 11 completed and 1 rejected.
- The second sliding Work Order has Frame Assembly done and Final Fabrication and Glass Installation Open.
- The casement Work Order has only Profile Cutting done.
- Each card has shop-floor instructions in the cutting instructions field: the cutting, glass or hardware list for that operation and quantity.

### Step 10. Cutting Plans

Open **Cutting Plan**. Four plans, all Released:

| Plan for | Units | New bars (6 m) | Bars from remnants | Utilisation | Reusable offcut | Scrap |
|---|---|---|---|---|---|---|
| Sliding window | 24 | 116 | 0 | 89.24% | 72.5 m | 0.8 m |
| Casement window | 16 | 53 | 0 | 93.08% | 14.5 m | 6.5 m |
| Curtain wall | 4 | 29 | 0 | 84.83% | 25.8 m | 0.2 m |
| Sliding window (second batch) | 4 | 20 | 2 | 83.57% | 19.9 m | 0.2 m |

Open a plan to see each bar: its pieces in cutting order, used length, offcut, and whether the offcut is reusable. Offcuts below the minimum (300 mm) are not reusable. Reusable offcuts become **Profile Remnant** records. The fourth plan cuts two bars from remnants the first plan released.

### Step 11. Fabrication Inspection (QC)

Open **Fabrication Inspection**. Twelve inspections across the Work Orders, with the checks Profile dimensions, Cutting accuracy, Frame assembly, Glass fitting, Hardware operation, Surface finish, Joint quality and Overall dimensions.

| Status | What it shows |
|---|---|
| Passed | most inspections, including all on the completed Work Orders |
| Failed | the second sliding Work Order: Joint quality failed, with a corrective action ("Re-weld corner joint and re-run the assembly check") |
| Open | one glass partition inspection with Glass fitting still empty |

Rejected quantity is 1 on the sliding and curtain wall final inspections.

### Step 12. Delivery Note (QC gate)

Open **Delivery Note**. Three, all for ABC Infrastructure Pvt Ltd: 10 sliding windows (SO-001), 20 glass partitions (SO-002), 2 curtain wall sections (SO-003). Each ships from a Work Order that has a Passed inspection and no Failed one.

The gate is on (BOQ Settings > Require QC before dispatch).

Try the gate: create a Delivery Note from DEMO-SO-001 with only the second sliding line (Floors 1-2). It saves, but Submit is refused with "has a Failed inspection". Open that Fabrication Inspection, set Joint quality to Pass, save (status becomes Passed), then submit the Delivery Note again.

### Step 13. Installation Note

Open **Installation Note**. Three, one per Delivery Note:

| Note | State |
|---|---|
| First | Submitted: all checks Pass, customer sign-off recorded (Site engineer, ABC Infrastructure Pvt Ltd) |
| Second | Draft with an open snag list: SNAG-01 silicone gap at the east mullion joint, SNAG-02 handle on W-07 binds |
| Third | Draft, in progress: three checks done, customer inspection pending |

The checks are Frame level and plumb, Fixing and anchoring complete, Sealant and gaskets complete, Hardware operation smooth, Glass clean and undamaged, Drainage and weep holes clear, Site cleaned.

Try: open the second note. Submit is refused while a check is Fail. Set the two failed checks to Pass with a remark, enter the customer sign-off name and date, then submit.

## 4. Things worth testing

1. **Independent project rates.** DEMO-EST-004 uses labour 720 and transport 150 with Black; DEMO-EST-005 uses labour 610 and transport 95 with White. The template and the main project use 650 and 120. Change the labour rate on EST-004: EST-005, EST-001 and the template stay as they were.
2. **Colour-wise rates.** The Colour master holds an amount per colour (White 0, Black 25, Grey 20, Bronze 45, Natural Anodised 55, Custom 80 per metre). Change a colour on a component and its colour amount follows.
3. **Profile on Item.** Open any aluminium Item: it is linked to a Profile. Picking items in an Estimate shows the Profile, and the bulk picker can filter by Profile.
4. **Approval locks.** Edit an approved Product Design: it is locked. Use New Revision.
5. **Shortage.** Compare a Sales Order's requirement with stock and the Material Request.

## 5. Quick map

Estimate > Product Design > Engineering Document > Product Costing > Quotation > Sales Order > Material Request > Purchase Order and Receipt > BOM > Work Order > Job Card > Cutting Plan > Fabrication Inspection > Delivery Note > Installation Note.

Open any document and use its Connections panel or its reference fields to move along the chain.

## 6. Reset

**BOQ Settings > Demo Data > Remove Demo Data** removes the demo documents. Add the masters too from the shell with `bench --site <site> execute construction_boq.demo.reset.run --kwargs '{"masters": 1}'`. See `docs/DEMO_DATA.md` for limits.

## 7. Known differences

- Fabrication Inspection has Open, Passed and Failed only; "pending" is an open check and "rework" is a corrected, re-inspected failure.
- Installation snags are recorded as failed checks and remarks; there is no separate snag table.
- DEMO-EST-003 is Draft although its Quotation, Sales Order and BOM exist.
- The first Delivery Note ships 10 sliding windows; its Work Order produced 11.
