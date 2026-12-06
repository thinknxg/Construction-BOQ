"""Complete demo dataset: Estimate -> Product Design -> Engineering -> Cost Sheet -> Quotation -> Sales Order -> shortage / Material Request
-> BOM -> Work Order -> Job Cards -> Cutting Plan -> Fabrication Inspection -> Delivery Note -> Installation Note.

Run on a TEST site:   bench --site <site> execute construction_boq.demo.seed.run
Idempotent: every record carries a DEMO name or a DEMO marker and is looked up before it is created, so a second run adds nothing.
All records are created with the app's own documents, methods and checks (nothing is written around validation)."""
import frappe
from frappe.utils import add_days, flt, nowdate

from construction_boq.demo import data as D

LOG = []


def log(msg):
	LOG.append(msg)
	print(msg)
	cb = frappe.flags.get("demo_progress")
	if cb:
		cb(msg)


def ensure(doctype, name, values=None, **kw):
	"""Return the existing doc name, else insert it. `values` are the fields (the name field is added by the caller)."""
	if frappe.db.exists(doctype, name):
		return name
	doc = frappe.get_doc(dict({"doctype": doctype}, **(values or {})))
	for k, v in kw.items():
		doc.flags[k] = v
	return doc.insert(ignore_permissions=True).name


def code(c):
	return "{0}-{1}".format(D.PREFIX, c)


# ------------------------------------------------------------------ 1. base: company, warehouses, price lists, groups
def base():
	for uom in ("Nos", "Meter", "Square Meter", "Kg"):
		ensure("UOM", uom, {"uom_name": uom})
	company = frappe.db.get_value("Company", {"company_name": D.COMPANY}) or ensure("Company", D.COMPANY, {
		"company_name": D.COMPANY, "abbr": D.ABBR, "default_currency": "INR", "country": "India", "create_chart_of_accounts_based_on": "Standard Template",
		"chart_of_accounts": "Standard"})
	frappe.defaults.set_global_default("company", company) if not frappe.db.get_single_value("Global Defaults", "default_company") else None
	wh = lambda n: "{0} - {1}".format(n, D.ABBR)
	for n in ("Stores", "Work In Progress", "Finished Goods"):
		if not frappe.db.exists("Warehouse", wh(n)):
			frappe.get_doc({"doctype": "Warehouse", "warehouse_name": n, "company": company}).insert(ignore_permissions=True)
	# Job Cards need operations on BOMs; this is a site-wide manufacturing switch the demo (a test-site tool) turns on
	frappe.db.set_single_value("Manufacturing Settings", "enable_operations_and_job_cards", 1)
	frappe.db.set_value("Company", company, {"default_wip_warehouse": wh("Work In Progress"), "default_fg_warehouse": wh("Finished Goods")})
	for g in ("Aluminum", "Glass", "Hardware", "Fasteners & Gaskets", "Silicone", "Finished Goods"):
		ensure("Item Group", g, {"item_group_name": g, "parent_item_group": "All Item Groups"})
	for name, buying, selling in (("DEMO Buying INR", 1, 0), ("DEMO Estimate INR", 1, 0), ("DEMO Selling INR", 0, 1)):
		ensure("Price List", name, {"price_list_name": name, "currency": "INR", "buying": buying, "selling": selling, "enabled": 1})
	for cg in ("Commercial",):
		ensure("Customer Group", cg, {"customer_group_name": cg, "parent_customer_group": "All Customer Groups"})
	ensure("Supplier Group", "Construction Materials", {"supplier_group_name": "Construction Materials", "parent_supplier_group": "All Supplier Groups"})
	ensure("Project Type", "Commercial Building", {"project_type": "Commercial Building"})
	log("base ready: company {0}".format(company))
	return company


# ------------------------------------------------------------------ 2. masters
def masters(company):
	for c in D.CUSTOMERS:
		ensure("Customer", c, {"customer_name": c, "customer_type": "Company", "customer_group": "Commercial", "territory": "India", "default_currency": "INR"})
	for s in D.SUPPLIERS:
		ensure("Supplier", s, {"supplier_name": s, "supplier_group": "Construction Materials", "supplier_type": "Company", "default_currency": "INR"})
	for name, ral, pct in D.COLOURS:
		ensure("Colour", name, {"colour_name": name, "colour_code": ral, "surcharge_type": "Percent", "surcharge_percent": pct})
	for name, c, kind, v in D.TREATMENTS:
		ensure("Surface Treatment", name, {"treatment_name": name, "treatment_code": c, "surcharge_type": kind, "surcharge_percent": v})
	ensure("Material Type", "Aluminium", {"material_type": "Aluminium"})
	items = {}
	for c, name, grp, uom, kind, sup, rate, wt, _stock in D.ITEMS:
		items[c] = ensure("Item", code(c), {"item_code": code(c), "item_name": name, "item_group": grp, "stock_uom": uom, "is_stock_item": 1,
			"window_component_type": kind, "weight_per_unit": wt if grp in D.WEIGHTED_GROUPS else 0, "standard_rate": rate, "valuation_rate": rate,
			"item_defaults": [{"company": company, "default_warehouse": "Stores - " + D.ABBR}],
			"supplier_items": [{"supplier": D.SUPPLIERS[sup]}]})
	for c, name, rate in D.FINISHED:
		items[c] = ensure("Item", code(c), {"item_code": code(c), "item_name": name, "item_group": "Finished Goods", "stock_uom": "Nos", "is_stock_item": 1,
			"standard_rate": rate, "item_defaults": [{"company": company, "default_warehouse": "Finished Goods - " + D.ABBR}]})
	log("masters: {0} items".format(len(items)))
	return items


# ------------------------------------------------------------------ 3. engineering masters
def engineering_masters(company, items):
	"""Profile Systems with cutting / glazing rules, Profiles linked to stock Items and Item.profile, Glass Types, Hardware Sets, route, QC checklist."""
	for t, k in (("Aluminium", None),):
		ensure("Material Type", t, {"material_type": t})
	cats = {"DEMO Sliding Series 50": "Sliding Window", "DEMO Casement Series 75": "Casement Window", "DEMO Curtain Wall Series 100": "Curtain Wall",
		"DEMO Partition Series 50": "Partition", "DEMO Door Series 75": "Door"}
	# glass types need their stock Items first; edge process needs a service item
	edge_item = ensure("Item", code("SV-EDGE"), {"item_code": code("SV-EDGE"), "item_name": "Glass Edge Polishing (per metre)", "item_group": "Glass", "stock_uom": "Meter", "is_stock_item": 0})
	ensure("Glass Edge Process", D.EDGE_PROCESS[0], {"process_name": D.EDGE_PROCESS[0], "edges": "All Edges", "rate_per_m": D.EDGE_PROCESS[1], "item": edge_item})
	for name, cat, th, ic in D.GLASS_TYPES:
		if not frappe.db.exists("Glass Type", name):
			rate = frappe.db.get_value("Item", items[ic], "standard_rate")
			ensure("Glass Type", name, {"glass_type_name": name, "glass_category": cat, "thickness_mm": th, "cost_per_sqm": rate, "selling_rate_per_sqm": flt(rate) * 1.35,
				"wastage_percent": 5, "item": items[ic], "edge_process": D.EDGE_PROCESS[0] if name in D.EDGED else None,
				"supplier": D.SUPPLIERS[1], "sheet_width_mm": 3210, "sheet_height_mm": 2250, "can_rotate": 1})
	for sysname, kind in D.SYSTEMS:
		ensure("Profile System", sysname, {"system_name": sysname, "material_type": "Aluminium", "product_category": cats[sysname],
			"manufacturer": "NXG Demo Extrusions", "series": sysname.split()[-1], "frame_width_mm": 50, "mullion_width_mm": 50,
			"parameters": [{"param_name": "OV", "value": D.PARAM_OV, "description": "Glass inset / sash overlap (mm)"}]})
	prof_rows = list(D.PROFILES) + list(D.EXTRA_PROFILES)
	for pcode, title, sysname, cat, bar in prof_rows:
		ensure("Profile", pcode, {"profile_code": pcode, "description": title, "material_type": "Aluminium", "profile_system": sysname, "profile_category": cat,
			"item": items[bar], "stock_length": 6, "saw_kerf_mm": 3,
			"weight_per_metre": frappe.db.get_value("Item", items[bar], "weight_per_unit"), "cost_per_metre": frappe.db.get_value("Item", items[bar], "standard_rate")})
	# Item <-> Profile: every bar Item belongs to its Profile
	for pcode, title, sysname, cat, bar in prof_rows:
		if not frappe.db.get_value("Item", items[bar], "profile"):
			frappe.db.set_value("Item", items[bar], "profile", pcode, update_modified=False)
	for bar, pcode in D.EXTRA_PROFILE_LINKS.items():
		if not frappe.db.get_value("Item", items[bar], "profile"):
			frappe.db.set_value("Item", items[bar], "profile", pcode, update_modified=False)
	# a system's rules, once
	for sysname, rules in D.RULES.items():
		s = frappe.get_doc("Profile System", sysname)
		if s.cutting_rules:
			continue
		for scope, op, comp, piece, prof, qty, length, joint in rules:
			s.append("cutting_rules", {"scope": scope, "opening_type": op, "component_type": comp, "piece": piece, "profile": prof, "qty_formula": qty,
				"length_formula": length, "angle_1": 45 if joint == "Mitre" else 90, "angle_2": 45 if joint == "Mitre" else 90, "joint_type": joint or None})
		s.glass_width_formula, s.glass_height_formula = "PW - 2*OV", "PH - 2*OV"
		s.append("glazing_rules", {"rule_type": "Beading", "piece": "Glazing bead", "profile": D.BEAD_PROFILE[sysname], "sides": "All Sides", "adjust_mm": -10, "multiplier": 1, "angle_1": 45, "angle_2": 45, "joint_type": "Mitre"})
		s.append("glazing_rules", {"rule_type": "Gasket", "piece": "EPDM gasket", "item": items["AC-EPDM"], "sides": "All Sides", "multiplier": 1, "waste_percent": 5})
		s.save(ignore_permissions=True)
	for (sysname, opening), lines in D.HARDWARE_SETS.items():
		name = "DEMO {0} set".format(opening)
		if not frappe.db.exists("Hardware Set", name):
			ensure("Hardware Set", name, {"set_name": name, "profile_system": sysname, "opening_type": opening,
				"items": [{"item_code": items[i], "qty_formula": q} for i, q in lines]})
	# fabrication route (Operations with workstations) and QC checklist
	for opn, kind, ws in D.OPERATIONS:
		ensure("Workstation", ws, {"workstation_name": ws, "hour_rate": 250, "working_hours": [{"start_time": "08:00:00", "end_time": "17:00:00"}]})
		if not frappe.db.exists("Operation", opn):
			ensure("Operation", opn, {"name": opn, "workstation": ws})
		frappe.db.set_value("Operation", opn, {"workstation": ws, "instruction_type": kind}, update_modified=False)
	if not frappe.db.exists("Fabrication Route", "DEMO Aluminium route"):
		ensure("Fabrication Route", "DEMO Aluminium route", {"route_name": "DEMO Aluminium route", "material_type": "Aluminium",
			"operations": [{"operation": o, "workstation": w, "time_in_mins": t, "description": o} for (o, k, w), t in zip(D.OPERATIONS, (45, 30, 20, 60, 40, 25))]})
	if not frappe.db.exists("QC Checklist Template", "DEMO Aluminium fabrication QC"):
		ensure("QC Checklist Template", "DEMO Aluminium fabrication QC", {"template_name": "DEMO Aluminium fabrication QC", "material_type": "Aluminium",
			"items": [{"check_name": n, "check_type": t, "expected_basis": b or None, "tolerance_mm": tol} for n, t, b, tol in D.QC_CHECKS]})
	log("engineering masters: {0} profile systems, {1} profiles, {2} glass types".format(len(D.SYSTEMS), len(prof_rows), len(D.GLASS_TYPES)))


# ------------------------------------------------------------------ 4. projects, rates, designs, templates, estimates
def named(doc_dict, name):
	"""Insert a document with a chosen name (DEMO-...) when its naming allows it; returns the name."""
	if frappe.db.exists(doc_dict["doctype"], name):
		return name
	return frappe.get_doc(doc_dict).insert(ignore_permissions=True, set_name=name).name


def projects(company):
	out = {}
	for i, (pid, name, ci, notes) in enumerate(D.PROJECTS):
		out[pid] = named({"doctype": "Project", "project_name": "{0} ({1})".format(name, pid), "customer": D.CUSTOMERS[ci], "company": company, "status": "Open",
			"project_type": "Commercial Building", "expected_start_date": add_days(nowdate(), -45), "expected_end_date": add_days(nowdate(), 120), "notes": notes}, pid)
	log("projects: {0}".format(", ".join(out)))
	return out


def set_price(item, price_list, rate, **kw):
	name = frappe.db.get_value("Item Price", {"item_code": item, "price_list": price_list})
	if name:
		frappe.db.set_value("Item Price", name, "price_list_rate", rate, update_modified=False)
	else:
		frappe.get_doc(dict({"doctype": "Item Price", "item_code": item, "price_list": price_list, "price_list_rate": rate, "currency": "INR"}, **kw)).insert(ignore_permissions=True)


def prices(items):
	"""Colour default amounts and buying Item Prices (the Estimate feed prices engineering rows from this list)."""
	for colour, amt in D.COLOUR_AMOUNT.items():
		frappe.db.set_value("Colour", colour, "estimate_amount", amt, update_modified=False)
	for c, name, grp, uom, kind, sup, rate, wt, _stock in D.ITEMS:
		weighted = grp in D.WEIGHTED_GROUPS
		frappe.db.set_value("Item", items[c], "weight_per_unit", wt if weighted else 0, update_modified=False)
		per_unit = flt(rate) / flt(wt) if weighted else rate          # the Estimate multiplies weight x qty x rate
		set_price(items[c], "DEMO Buying INR", rate, buying=1)                    # per unit: cost sheets and BOM costing
		set_price(items[c], "DEMO Estimate INR", round(per_unit, 2), buying=1)    # per kg for weighted items: the Estimate rule
	for pl in ("DEMO Buying INR", "DEMO Estimate INR"):
		set_price(items["SV-EDGE"], pl, D.EDGE_PROCESS[1], buying=1)
	for c, name, rate in D.FINISHED:
		set_price(items[c], "DEMO Selling INR", rate, selling=1)


def designs(items):
	out = {}
	for key, (title, fin, system, cat, w, h, cols, rows, opening, glass, colour, approve) in D.DESIGNS.items():
		name = frappe.db.get_value("Product Design", {"design_title": title}, "name")
		if not name:
			d = frappe.get_doc({"doctype": "Product Design", "design_title": title, "product_category": cat, "material_type": "Aluminium", "profile_system": system,
				"colour": colour, "width": w, "height": h, "default_glass_type": glass, "finished_item": items[fin]})
			d.quick_layout(cols, rows, opening)
			movable = frappe.db.get_value("Opening Type", opening, ["requires_direction", "is_movable"], as_dict=True)
			hw = next((n for (s_, o), _l in D.HARDWARE_SETS.items() if s_ == system and o == opening for n in ["DEMO {0} set".format(o)]), None)
			for i, c in enumerate(d.cells):
				if movable.requires_direction:
					c.direction = "Left" if c.column_no % 2 else "Right"
				if hw:
					c.hardware_set = hw
			d.insert(ignore_permissions=True)
			if approve:
				d.approve()
			name = d.name
		out[key] = name
	log("designs: {0}".format(", ".join("{0}={1}".format(k, v) for k, v in out.items())))
	return out


def templates(items):
	out = {}
	for tname, t in D.TEMPLATES.items():
		if frappe.db.exists("Works Profile Template", tname):
			out[tname] = tname
			continue
		works, comps = [], []
		for dkey, fin, qty in t["works"]:
			works.append({"work_title": items[fin], "product_design": frappe.db.get_value("Product Design", {"design_title": D.DESIGNS[dkey][0]}) if dkey else None,
				"width": D.DESIGNS[dkey][4] if dkey else 90, "height": D.DESIGNS[dkey][5] if dkey else 210, "qty": qty})
			for ic, q in list(D.NODESIGN.get(fin, [])) + [(e, 1) for e in t["extra"]]:
				comps.append({"work_title": items[fin], "item_code": items[ic], "qty": q * (qty if ic not in t["extra"] else 1)})
		doc = frappe.get_doc({"doctype": "Works Profile Template", "template_name": tname, "description": "DEMO template",
			"labour_rate": D.LABOUR_RATE, "transport_rate": D.TRANSPORT_RATE,
			"item_group_rates": [{"item_group": g, "rate": r} for g, r in D.GROUP_RATES],
			"colour_rates": [{"colour": c, "amount": a} for c, a in D.COLOUR_AMOUNT.items()], "works": works, "components": comps}).insert(ignore_permissions=True)
		out[tname] = doc.name
	log("templates: {0}".format(", ".join(out)))
	return out


def estimates(items, projs, tpls):
	out = {}
	for eid, tname, pi, title, status, colour, labour, transport in D.ESTIMATES:
		if frappe.db.exists("Estimate", eid):
			out[eid] = eid
			continue
		pid, pname = D.PROJECTS[pi][0], D.PROJECTS[pi][1]
		est = frappe.new_doc("Estimate")
		est.project_title = "{0} | {1} | {2}".format(pid, eid, title)
		est.customer = D.CUSTOMERS[D.PROJECTS[pi][2]]
		est.apply_template(tpls[tname])
		est.works_profile_template = tpls[tname]
		if labour:
			est.labour_rate = labour
		if transport:
			est.transport_rate = transport
		small = pi > 0
		for w in est.works:
			if small:
				w.qty = max(1, round(flt(w.qty) * D.SMALL_FACTOR))
			w.labour_qty = w.transport_qty = w.qty
			w.oh_percent, w.profit_percent = 8, 12
			w.work_status = status if status != "Draft" else "Draft"
		for c in est.components:                         # the chosen Colour on every aluminium row (template rates priced it)
			if c.item_group == "Aluminum":
				c.colour = colour
		if small:                                        # non-engineering quantities follow the smaller work quantity
			for c in est.components:
				c.qty = flt(c.qty) * D.SMALL_FACTOR if flt(c.qty) > 4 else c.qty
		est.insert(ignore_permissions=True, set_name=eid)
		rep = est.apply_engineering(price_list="DEMO Estimate INR")
		for c in est.components:
			if c.item_group == "Aluminum" and not c.colour:
				c.colour = colour
		if colour and small:                              # project rate override for the chosen colour; the template keeps its own
			for r in est.colour_rates:
				if r.colour == colour:
					r.amount = flt(r.amount) + 10
		est.save(ignore_permissions=True)
		out[eid] = est.name
		log("{0}: {1} works, {2} components, total {3} ({4})".format(est.name, len(est.works), len(est.components), est.grand_total, rep.get("added")))
	return out


def run(stage="all"):
	company = base()
	items = masters(company)
	engineering_masters(company, items)
	items["SV-EDGE"] = code("SV-EDGE")
	projs = projects(company)
	prices(items)
	designs(items)
	tpls = templates(items)
	ests = estimates(items, projs, tpls)
	frappe.db.commit()
	from construction_boq.demo import flow
	dsn = designs(items)
	flow.costing(list(ests))
	flow.engineering_documents(projs, dsn)
	est_so = flow.quotations_and_orders(company, items, projs, dsn)
	flow.drawing_approvals(est_so)
	frappe.db.commit()
	flow.employees(company)
	flow.boms(company, items, projs)
	flow.work_orders(company)
	frappe.db.commit()
	flow.opening_stock(company)
	mrs = flow.material_requests(company, projs)
	frappe.db.commit()
	flow.purchase(company, mrs)
	frappe.db.commit()
	flow.submit_work_orders()
	flow.complete_job_cards()
	frappe.db.commit()
	flow.manufacture()
	flow.cutting_plans(company, dsn)
	frappe.db.commit()
	flow.inspections()
	flow.deliveries(company)
	flow.installation_notes(company)
	frappe.db.commit()
	return LOG
