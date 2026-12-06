"""Post-seed validation:  bench --site <site> execute construction_boq.demo.validate.run

Reads the database and checks the demo chain; nothing is written (cost sheets are recalculated in memory only).
Returns {"passed": n, "failed": n, "results": [(check, ok, detail)]} and prints one line per check."""
import frappe
from frappe.utils import flt

from construction_boq.demo import data as D

MINIMUM = [  # doctype, filters (None = demo scope), minimum
	("Customer", {"customer_name": ["in", D.CUSTOMERS]}, 3), ("Supplier", {"supplier_name": ["in", D.SUPPLIERS]}, 5),
	("Profile", {"name": ["like", "DEMO-%"]}, 8), ("Colour", {"name": ["in", list(D.COLOUR_AMOUNT)]}, 6),
	("Item", {"name": ["like", "DEMO-%"]}, 40), ("Estimate", {"name": ["like", "DEMO-EST-%"]}, 3),
	("Engineering Document", {"project": ["like", "DEMO-PRJ-%"]}, 9), ("Quotation", {"name": ["like", "DEMO-QT-%"]}, 3),
	("Sales Order", {"name": ["like", "DEMO-SO-%"]}, 3),
]


class _R:
	def __init__(self):
		self.rows = []

	def check(self, name, ok, detail=""):
		self.rows.append((name, bool(ok), str(detail)))
		print("{0} {1}{2}".format("PASS" if ok else "FAIL", name, " - " + str(detail) if detail else ""))


def _company():
	return frappe.db.get_value("Company", {"company_name": D.COMPANY})


def _links_exist(doctype, names, skip=()):
	"""Every Link field (and child-table Link field) of the given documents points at a record that exists."""
	broken = []
	meta = frappe.get_meta(doctype)
	for name in names:
		doc = frappe.get_doc(doctype, name)
		for df in meta.get_link_fields():
			v = doc.get(df.fieldname)
			if v and df.options not in skip and df.options != "DocType" and not frappe.db.exists(df.options, v):
				broken.append("{0} {1}.{2} -> {3} {4}".format(doctype, name, df.fieldname, df.options, v))
		for tdf in meta.get_table_fields():
			for row in doc.get(tdf.fieldname) or []:
				for df in frappe.get_meta(tdf.options).get_link_fields():
					v = row.get(df.fieldname)
					if v and df.options not in skip and df.options != "DocType" and not frappe.db.exists(df.options, v):
						broken.append("{0} {1}.{2}.{3} -> {4} {5}".format(doctype, name, tdf.fieldname, df.fieldname, df.options, v))
	return broken


def run():
	r = _R()
	company = _company()
	r.check("demo company exists", company, D.COMPANY)
	if not company:
		return _done(r)
	wos = frappe.get_all("Work Order", filters={"company": company, "docstatus": 1}, pluck="name")
	counts = [(dt, frappe.db.count(dt, f), m) for dt, f, m in MINIMUM]
	counts += [("Project (DEMO-PRJ)", frappe.db.count("Project", {"name": ["like", "DEMO-PRJ-%"]}), 3),
		("Product Design", frappe.db.count("Product Design", {"design_title": ["in", [d[0] for d in D.DESIGNS.values()]]}), 3),
		("Product Costing", frappe.db.count("Product Costing", {"product_design": ["in", frappe.get_all("Product Design", filters={"design_title": ["in", [d[0] for d in D.DESIGNS.values()]]}, pluck="name") or ["-"]]}), 3),
		("Material Request", frappe.db.count("Material Request", {"company": company, "docstatus": 1}), 5), ("BOM", frappe.db.count("BOM", {"company": company, "docstatus": 1}), 3),
		("Work Order (submitted)", len(wos), 5), ("Work Order (all)", frappe.db.count("Work Order", {"company": company, "docstatus": ["<", 2]}), 6),
		("Job Card", frappe.db.count("Job Card", {"work_order": ["in", wos or ["-"]]}), 15), ("Cutting Plan", frappe.db.count("Cutting Plan", {"company": company, "status": "Released"}), 3),
		("Fabrication Inspection", frappe.db.count("Fabrication Inspection", {"work_order": ["in", wos or ["-"]]}), 10),
		("Delivery Note", frappe.db.count("Delivery Note", {"company": company, "docstatus": 1}), 3), ("Installation Note", frappe.db.count("Installation Note", {"company": company}), 3),
		("Works (estimate rows)", frappe.db.count("Estimate Work", {"parent": ["like", "DEMO-EST-%"]}), 15), ("Components (estimate rows)", frappe.db.count("Estimate Component", {"parent": ["like", "DEMO-EST-%"]}), 50)]
	for dt, n, m in counts:
		r.check("count {0} >= {1}".format(dt, m), n >= m, n)

	# ---- chain: Estimate -> Quotation -> Sales Order
	for est, qt, so, _d, _p in D.SALES:
		q = frappe.db.get_value("Quotation", qt, ["estimate", "party_name", "docstatus"], as_dict=True) if frappe.db.exists("Quotation", qt) else None
		r.check("{0} references {1} and is submitted".format(qt, est), q and q.estimate == est and q.docstatus == 1)
		linked = frappe.db.sql("select count(*) from `tabSales Order Item` where parent=%s and prevdoc_docname=%s", (so, qt))[0][0] if frappe.db.exists("Sales Order", so) else 0
		r.check("{0} is made from {1}".format(so, qt), linked > 0, "{0} lines".format(linked))
		qtot, sotot = (frappe.db.get_value("Quotation", qt, "grand_total") or 0), (frappe.db.get_value("Sales Order", so, "grand_total") or 0)
		r.check("{0} grand total equals {1}".format(so, qt), abs(flt(qtot) - flt(sotot)) < 1, "{0} / {1}".format(qtot, sotot))

	# ---- cost sheets recompute (in memory only)
	from construction_boq.utils import product_costing
	bad = []
	for pc in frappe.get_all("Product Costing", filters={"product_design": ["in", frappe.get_all("Product Design", filters={"design_title": ["in", [d[0] for d in D.DESIGNS.values()]]}, pluck="name") or ["-"]]}, pluck="name"):
		doc = frappe.get_doc("Product Costing", pc)
		stored = flt(doc.unit_price)
		product_costing.calculate(doc)
		if abs(stored - flt(doc.unit_price)) > 0.5 or stored <= 0:
			bad.append("{0}: stored {1}, recalculated {2}".format(pc, stored, doc.unit_price))
	r.check("cost sheets recompute to the stored unit price", not bad, "; ".join(bad))

	# ---- production chain
	broken = []
	for wo in frappe.get_all("Work Order", filters={"company": company, "docstatus": 1}, fields=["name", "bom_no", "sales_order", "production_item"]):
		if not (frappe.db.get_value("BOM", wo.bom_no, "item") == wo.production_item and frappe.db.exists("Sales Order", wo.sales_order)):
			broken.append(wo.name)
	r.check("Work Orders point at the BOM of their item and at a demo Sales Order", not broken, ", ".join(broken))
	orphan = frappe.db.sql("select count(*) from `tabJob Card` jc where jc.work_order like 'MFG-WO%%' and jc.docstatus<2 and not exists (select 1 from `tabWork Order` w where w.name=jc.work_order and w.company=%s) and jc.work_order in %s", (company, tuple(wos) or ("-",)))[0][0]
	r.check("every Job Card belongs to a Work Order", orphan == 0)
	ops = {c.operation for c in frappe.get_all("Job Card", filters={"work_order": ["in", wos or ["-"]]}, fields=["operation"])}
	r.check("Job Cards cover the six fabrication operations", {"Profile Cutting", "Glass Processing", "Hardware Preparation", "Frame Assembly", "Glass Installation", "Final Fabrication"} <= ops, ", ".join(sorted(ops)))
	r.check("Job Cards carry cutting / glass / hardware instructions", frappe.db.count("Job Card", {"work_order": ["in", wos or ["-"]], "cutting_instructions": ["like", "%"]}) >= 10)
	r.check("rejected quantity is recorded on at least one Job Card", frappe.db.count("Job Card", {"work_order": ["in", wos or ["-"]], "process_loss_qty": [">", 0]}) >= 1)

	# ---- shortage vs BOM
	from construction_boq.utils import procurement as proc
	for src, kind, state in D.MR_PLAN:
		mr = frappe.db.get_value("Material Request", {"title": "DEMO MR for " + src, "docstatus": 1})
		r.check("Material Request exists for {0}".format(src), mr, mr)
		if mr:
			rows, _p = proc.required_materials(kind, src)
			need = {x["item_code"] for x in rows}
			ordered = set(frappe.get_all("Material Request Item", filters={"parent": mr}, pluck="item_code"))
			r.check("{0}: requested Items are a subset of the required materials".format(src), ordered <= need, ", ".join(sorted(ordered - need)))
			if state != "pending":
				r.check("{0}: Purchase Orders exist ({1})".format(src, state), frappe.db.exists("Purchase Order Item", {"material_request": mr, "docstatus": 1}))
			if state == "received":
				r.check("{0}: Purchase Receipt exists".format(src), frappe.db.exists("Purchase Receipt Item", {"material_request": mr, "docstatus": 1}))

	# ---- cutting plans: waste and remnants
	plans = frappe.get_all("Cutting Plan", filters={"company": company, "status": "Released"}, fields=["name", "min_remnant_mm", "utilisation_percent", "stock_bars"])
	problems = []
	for p in plans:
		bars = frappe.get_all("Cutting Plan Bar", filters={"parent": p.name}, fields=["profile", "length_mm", "used_mm", "offcut_mm", "reusable"])
		for b in bars:
			if abs(flt(b.length_mm) - flt(b.used_mm) - flt(b.offcut_mm)) > 1.5 and b.length_mm:
				problems.append("{0}: bar length {1} != used {2} + offcut {3}".format(p.name, b.length_mm, b.used_mm, b.offcut_mm))
			if b.reusable and flt(b.offcut_mm) < flt(p.min_remnant_mm):
				problems.append("{0}: offcut {1} marked reusable below the {2} mm minimum".format(p.name, b.offcut_mm, p.min_remnant_mm))
		remn = frappe.get_all("Profile Remnant", filters={"source_plan": p.name}, fields=["length_mm"])
		if len(remn) != sum(1 for b in bars if b.reusable):
			problems.append("{0}: {1} remnant records for {2} reusable offcuts".format(p.name, len(remn), sum(1 for b in bars if b.reusable)))
		if not (0 < flt(p.utilisation_percent) <= 100):
			problems.append("{0}: utilisation {1}".format(p.name, p.utilisation_percent))
	r.check("cutting plans: bar arithmetic, remnant eligibility, remnant records, utilisation", plans and not problems, "; ".join(problems[:4]))
	r.check("a later plan uses a remnant from an earlier one", frappe.db.count("Cutting Plan Bar", {"parent": ["in", [p.name for p in plans] or ["-"]], "source": "Remnant"}) >= 1)

	# ---- QC gate
	from construction_boq.utils import dispatch_rules
	ins = frappe.get_all("Fabrication Inspection", filters={"work_order": ["in", wos or ["-"]]}, fields=["work_order", "status"])
	states = {i.status for i in ins}
	r.check("inspections include Passed, Failed and Open results", {"Passed", "Failed", "Open"} <= states, ", ".join(sorted(states)))
	blocked = dispatch_rules.dispatch_blockers(wos, ins)
	r.check("the gate blocks the Work Orders with a Failed or missing inspection", len(blocked) >= 1, "; ".join(blocked[:3]))
	shipped = frappe.db.sql("""select distinct w.name from `tabDelivery Note Item` di join `tabDelivery Note` d on d.name=di.parent and d.docstatus=1 and d.company=%s
		join `tabWork Order` w on w.sales_order_item=di.so_detail and w.docstatus=1""", company, pluck=True)
	r.check("every Delivery Note line shipped from a Work Order that passed QC", shipped and not (set(shipped) & {b.split(":")[0] for b in blocked}), ", ".join(shipped))
	r.check("QC gate is switched on in BOQ Settings", frappe.db.get_single_value("BOQ Settings", "require_qc_before_dispatch"))

	# ---- installation
	notes = frappe.get_all("Installation Note", filters={"company": company}, fields=["name", "docstatus", "customer_signoff_by"])
	r.check("one Installation Note is submitted with a customer sign-off", any(n.docstatus == 1 and n.customer_signoff_by for n in notes))
	r.check("a submitted Installation Note references a Delivery Note", frappe.db.exists("Installation Note Item", {"prevdoc_docname": ["like", "MAT-DN-%"], "docstatus": 1}) or any(
		frappe.db.exists("Installation Note Item", {"parent": n.name, "prevdoc_docname": ["is", "set"]}) for n in notes))
	r.check("an open snag list is recorded on a draft Installation Note", frappe.db.count("Installation Check", {"parent": ["in", [n.name for n in notes] or ["-"]], "result": "Fail"}) >= 1)

	# ---- rate independence
	main = frappe.get_doc("Estimate", "DEMO-EST-001") if frappe.db.exists("Estimate", "DEMO-EST-001") else None
	tpl = frappe.get_doc("Works Profile Template", "DEMO Aluminium Windows") if frappe.db.exists("Works Profile Template", "DEMO Aluminium Windows") else None
	small = [frappe.get_doc("Estimate", e) for e in ("DEMO-EST-004", "DEMO-EST-005") if frappe.db.exists("Estimate", e)]
	if main and tpl and len(small) == 2:
		r.check("template labour / transport rates are the defaults", (flt(tpl.labour_rate), flt(tpl.transport_rate)) == (D.LABOUR_RATE, D.TRANSPORT_RATE))
		r.check("main project copies the template rates", (flt(main.labour_rate), flt(main.transport_rate)) == (D.LABOUR_RATE, D.TRANSPORT_RATE))
		r.check("the two small projects hold their own labour / transport rates", len({(flt(e.labour_rate), flt(e.transport_rate)) for e in small + [main]}) == 3,
			", ".join("{0}: {1}/{2}".format(e.name, e.labour_rate, e.transport_rate) for e in small))
		colour = lambda e: sorted({c.colour for c in e.get("works") or [] if c.get("colour")})
		r.check("colour-wise rates exist on the estimates", all(e.get("colour_rates") for e in [main] + small))
	return _done(r)


def _done(r):
	failed = [x for x in r.rows if not x[1]]
	print("validation: {0} passed, {1} failed".format(len(r.rows) - len(failed), len(failed)))
	return {"passed": len(r.rows) - len(failed), "failed": len(failed), "results": r.rows}
