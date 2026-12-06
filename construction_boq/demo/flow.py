"""Demo stages after the estimates: cost sheets, engineering documents, quotations, sales orders (the later stages are added below)."""
import math
import frappe
from frappe.utils import add_days, flt, getdate, nowdate

from construction_boq.demo import data as D
from construction_boq.demo.seed import code, ensure, log


def design_of(est, work_title):
	for w in est.works:
		if w.work_title == work_title:
			return w.product_design
	return None


# ------------------------------------------------------------------ cost sheets
def costing(est_ids):
	"""One Product Costing per Product Design that has an approved status, then the Estimate Works pick up its price."""
	if not frappe.db.exists("Window Pricing Rule", D.PRICING_RULE["rule_name"]):
		frappe.get_doc(dict({"doctype": "Window Pricing Rule"}, **D.PRICING_RULE)).insert(ignore_permissions=True)
	for n, basis, rate in D.FAB_RULES:
		ensure("Fabrication Rule", n, {"rule_name": n, "basis": basis, "rate": rate, "material_type": "Aluminium"})
	sheets = {}
	for eid in est_ids:
		est = frappe.get_doc("Estimate", eid)
		changed = False
		for w in est.works:
			if not w.product_design or frappe.db.get_value("Product Design", w.product_design, "status") != "Approved":
				continue
			name = frappe.db.get_value("Product Costing", {"product_design": w.product_design, "price_tier": "Contractor"})
			if not name:
				pc = frappe.get_doc({"doctype": "Product Costing", "product_design": w.product_design, "price_tier": "Contractor", "qty": max(int(flt(w.qty)), 1)})
				pc.insert(ignore_permissions=True)
				pc.calculate()
				name = pc.name
			net = frappe.db.get_value("Product Costing", name, "net_price")
			if w.costing != name:
				w.costing, w.costing_price, w.price_tier, w.use_costing_rate = name, net, "Contractor", 1
				changed = True
			sheets[w.product_design] = name
		if changed:
			est.save(ignore_permissions=True)
	log("cost sheets: {0}".format(", ".join(sorted(set(sheets.values())))))
	return sheets


# ------------------------------------------------------------------ engineering documents (registered lists)
def list_csv(kind, d, eng):
	"""The engineering list as CSV text, with the project / estimate / design it came from in the header."""
	import csv, io
	buf = io.StringIO()
	w = csv.writer(buf)
	w.writerow(["# {0}".format(kind), "design", d.name, "revision", d.revision, "work", d.get("finished_item") or "", "colour", d.get("colour") or ""])
	prof = {p.name: p for p in frappe.get_all("Profile", fields=["name", "description", "cutting_allowance_mm", "saw_kerf_mm"])}
	if kind == "Cutting List":
		w.writerow(["Profile code", "Profile description", "Colour", "Required length (mm)", "Qty", "Cutting allowance (mm)", "Total required length (mm)", "Work reference"])
		for r in eng["cutting"]:
			p = prof.get(r["profile"])
			allow = flt(p.cutting_allowance_mm) + flt(p.saw_kerf_mm) if p else 0
			w.writerow([r["profile"], p.description if p else "", d.get("colour") or "", r["length_mm"], r["qty"], allow, round((r["length_mm"] + allow) * r["qty"], 1), "{0} / {1}".format(d.name, r["piece"])])
	elif kind == "Glass List":
		w.writerow(["Glass type", "Thickness (mm)", "Width (mm)", "Height (mm)", "Qty", "Area (m2)", "Edge processing", "Tempering required"])
		for g in eng["glass"]:
			gt = frappe.db.get_value("Glass Type", g["glass_type"], ["thickness_mm", "edge_process", "glass_category"], as_dict=True) or {}
			w.writerow([g["glass_type"], gt.get("thickness_mm"), g["width_mm"], g["height_mm"], g.get("qty", 1), g["area_m2"], gt.get("edge_process") or "None",
				"Yes" if gt.get("glass_category") in ("Toughened", "Double Glazed (IGU)") else "No"])
	else:
		w.writerow(["Hardware code", "Description", "Specification", "Qty", "Product / panels"])
		for h in eng["hardware"]:
			it = frappe.db.get_value("Item", h["item_code"], ["item_name", "description"], as_dict=True) or {}
			w.writerow([h["item_code"], it.get("item_name"), (it.get("description") or "").replace("\n", " ")[:60], h["qty"], "{0}: {1}".format(d.name, h.get("refs"))])
	return buf.getvalue()


def engineering_documents(projs, designs):
	from construction_boq.utils import engineering
	out = []
	proj = projs["DEMO-PRJ-001"]
	for key in ("SLD", "CSM", "PRT", "CW"):
		d = frappe.get_doc("Product Design", designs[key])
		if d.status != "Approved":
			continue
		eng = engineering.design_engineering(d)
		cut_len = sum(r["length_mm"] * r["qty"] for r in eng["cutting"]) / 1000.0
		glass_area = sum(g["width_mm"] * g["height_mm"] * g.get("qty", 1) for g in eng["glass"]) / 1e6
		for kind, doc_no, summary in (
				("Cutting List", "CUT", "{0} pieces, {1:.1f} m of profile".format(sum(r["qty"] for r in eng["cutting"]), cut_len)),
				("Glass List", "GLS", "{0} panes, {1:.2f} m2".format(sum(g.get("qty", 1) for g in eng["glass"]), glass_area)),
				("Hardware List", "HW", "{0} hardware lines".format(len(eng["hardware"])))):
			num = "DEMO-ENG-{0}-{1}".format(key, doc_no)
			if frappe.db.exists("Engineering Document", num):
				out.append(num)
				continue
			f = frappe.get_doc({"doctype": "File", "file_name": num + ".csv", "content": list_csv(kind, d, eng), "is_private": 1,
				"attached_to_doctype": "Engineering Document", "attached_to_name": num}).insert(ignore_permissions=True)
			frappe.get_doc({"doctype": "Engineering Document", "document_type": "Specification", "document_number": num, "title": "{0} - {1}".format(kind, d.design_title),
				"discipline": "Architectural", "project": proj, "status": "Draft", "current_revision": "R{0}".format(d.revision), 
				"current_file": f.file_url, "revision_description": "{0} from approved {1} revision {2}: {3}".format(kind, d.name, d.revision, summary),
				"revisions": [{"revision": "R{0}".format(d.revision), "revision_date": nowdate(), "description": "{0} - {1}".format(d.name, summary), "revision_status": "Approved", "is_current": 1, "file": f.file_url}]}
			).insert(ignore_permissions=True, set_name=num)
			from frappe.model.workflow import apply_workflow
			doc = frappe.get_doc("Engineering Document", num)
			for action in ("Submit for Review", "Approve") + (("Issue",) if kind == "Cutting List" else ()):
				doc = apply_workflow(doc, action)           # the document-control workflow decides, nothing is written around it
			out.append(num)
	log("engineering documents: {0}".format(len(out)))
	return out


# ------------------------------------------------------------------ quotations and sales orders
def sales_masters(company):
	acc = frappe.db.get_value("Account", {"account_name": "GST Payable 18%", "company": company})
	if not acc:
		parent = frappe.db.get_value("Account", {"account_name": "Duties and Taxes", "company": company}) or frappe.db.get_value("Account", {"account_name": "Current Liabilities", "company": company})
		acc = frappe.get_doc({"doctype": "Account", "account_name": "GST Payable 18%", "company": company, "parent_account": parent, "account_type": "Tax", "is_group": 0, "tax_rate": D.GST}).insert(ignore_permissions=True).name
	for n, pct, days in D.PAYMENT_TERMS:
		ensure("Payment Term", n, {"payment_term_name": n, "invoice_portion": pct, "credit_days": days})
	ensure("Payment Terms Template", "DEMO 30-60-10", {"template_name": "DEMO 30-60-10", "terms": [{"payment_term": n, "invoice_portion": pct, "credit_days": days} for n, pct, days in D.PAYMENT_TERMS]})
	ensure("Terms and Conditions", "DEMO Delivery Terms", {"title": "DEMO Delivery Terms", "selling": 1, "terms": D.DELIVERY_TERMS})
	return acc


def quotations_and_orders(company, items, projs, designs):
	from erpnext.selling.doctype.quotation.quotation import make_sales_order
	from construction_boq.utils import estimate_quotation
	tax_account = sales_masters(company)
	out = {}
	for eid, qid, sid, disc, po in D.SALES:
		est = frappe.get_doc("Estimate", eid)
		pid = est.project_title.split(" | ")[0]
		if not frappe.db.exists("Quotation", qid):
			q = estimate_quotation.make_quotation(eid)
			q.transaction_date, q.valid_till = nowdate(), add_days(nowdate(), 30)
			q.company, q.currency, q.selling_price_list = company, "INR", "DEMO Selling INR"
			q.additional_discount_percentage = disc
			q.payment_terms_template = "DEMO 30-60-10"
			q.tc_name = "DEMO Delivery Terms"
			q.terms = D.DELIVERY_TERMS
			q.set_warehouse = None
			q.append("taxes", {"charge_type": "On Net Total", "account_head": tax_account, "rate": D.GST, "description": "GST {0}%".format(D.GST)})
			q.insert(ignore_permissions=True, set_name=qid)
			q.submit()
		if not frappe.db.exists("Sales Order", sid):
			so = make_sales_order(qid)
			so.company, so.project, so.po_no, so.po_date = company, projs[pid], po, nowdate()
			so.delivery_date = add_days(nowdate(), 56)
			so.set_warehouse = "Finished Goods - " + D.ABBR
			split = D.SPLIT.get(sid, {})
			rows = []
			for it in so.items:
				fin = next((c for c, _n, _r in D.FINISHED if items[c] == it.item_code), None)
				if fin in split and flt(it.qty) > 1:
					n = len(split[fin])
					base_qty = int(flt(it.qty) // n)
					for k, label in enumerate(split[fin]):
						row = frappe.copy_doc(it) if hasattr(frappe, "copy_doc") else it
						row.qty = base_qty if k < n - 1 else flt(it.qty) - base_qty * (n - 1)
						row.description = "{0} - {1}".format(it.item_name, label)
						row.delivery_date = add_days(nowdate(), 56 + 14 * k)
						rows.append(row.as_dict() if hasattr(row, "as_dict") else row)
				else:
					it.delivery_date = so.delivery_date
					rows.append(it.as_dict())
			so.set("items", [])
			for r in rows:
				r.pop("name", None)
				so.append("items", r)
			so.insert(ignore_permissions=True, set_name=sid)
			so.submit()
		out[eid] = (qid, sid)
	log("quotations / sales orders: {0}".format(", ".join("{0}->{1}".format(a, b) for a, b in out.values())))
	return out


def drawing_approvals(est_so):
	"""The customer signs off every approved Product Design on its Sales Order (latest drawing version)."""
	n = 0
	for qid, sid in est_so.values():
		so = frappe.get_doc("Sales Order", sid)
		for design in sorted({i.product_design for i in so.items if i.get("product_design")}):
			if frappe.db.exists("Drawing Approval", {"sales_order": sid, "product_design": design}):
				continue
			frappe.get_doc({"doctype": "Drawing Approval", "sales_order": sid, "customer": so.customer, "product_design": design, "decision": "Approved",
				"signed_name": "Anil Menon (ABC Infrastructure)" if so.customer == D.CUSTOMERS[0] else "Authorised signatory", "signed_on": nowdate(),
				"design_modified": str(frappe.db.get_value("Product Design", design, "modified")), "comments": "DEMO drawing sign-off"}).insert(ignore_permissions=True)
			n += 1
	log("drawing approvals added: {0}".format(n))


# ------------------------------------------------------------------ BOM, Work Orders, Job Cards
EMPLOYEES = [("Ravi Kumar", "Cutting Operator"), ("Joseph Thomas", "Glass Technician"), ("Suresh Nair", "Hardware Fitter"),
	("Anoop Mathew", "Assembly Fitter"), ("Shibu George", "Glazier"), ("Meera Pillai", "QC Inspector")]


def employees(company):
	out = []
	for name, role in EMPLOYEES:
		emp = frappe.db.get_value("Employee", {"employee_name": "DEMO " + name})
		if not emp:
			emp = frappe.get_doc({"doctype": "Employee", "first_name": "DEMO " + name, "gender": "Male" if name != "Meera Pillai" else "Female", "date_of_birth": "1990-05-12",
				"date_of_joining": "2022-04-01", "status": "Active", "company": company, "designation": None}).insert(ignore_permissions=True).name
		out.append(emp)
	return out


def boms(company, items, projs):
	"""One submitted BOM per (finished Item, approved Product Design) that a Sales Order line uses, built from the design's engineering."""
	from construction_boq.utils import production
	out = {}
	for _eid, (_qid, sid) in {s[0]: (s[1], s[2]) for s in D.SALES}.items():
		so = frappe.get_doc("Sales Order", sid)
		for it in so.items:
			if not it.get("product_design") or (it.item_code, it.product_design) in out:
				continue
			name = production.make_bom(it.product_design, it.item_code, company)
			bom = frappe.get_doc("BOM", name)
			if bom.docstatus == 0:
				bom.project = so.project
				bom.save(ignore_permissions=True)
				bom.submit()
			out[(it.item_code, it.product_design)] = name
	log("boms: {0}".format(", ".join(out.values())))
	return out


def work_orders(company):
	from construction_boq.utils import sales_flow
	out = []
	for _e, _q, sid, _d, _p in D.SALES:
		res = sales_flow.make_work_orders(sid)
		out += res["work_orders"]
	log("work orders created: {0}".format(len(out)))
	return out


# ------------------------------------------------------------------ stock, shortage, Material Requests, purchase
def _aggregate_requirements():
	from construction_boq.utils import procurement as proc
	need, per_source = {}, {}
	for src, kind, _st in D.MR_PLAN:
		rows, _plan = proc.required_materials(kind, src)
		per_source[src] = rows
		for r in rows:
			need[r["item_code"]] = max(need.get(r["item_code"], 0), flt(r["qty"]))
	return need, per_source


def opening_stock(company):
	"""Opening stock set so that the materials fall short of the requirement by the same ratios as the brief's shortage table."""
	import math
	if frappe.db.exists("Stock Entry", {"remarks": "DEMO opening stock", "docstatus": 1}):
		return
	need, _ = _aggregate_requirements()
	kind = {r.name: r.window_component_type for r in frappe.get_all("Item", filters={"name": ["in", list(need)], "is_stock_item": 1}, fields=["name", "window_component_type"])}
	lines = []
	for item, qty in need.items():
		if item not in kind:
			continue                                                  # service Items (edge polishing) are not stocked
		ratio = D.STOCK_RATIO.get(kind.get(item), D.STOCK_RATIO_OTHER)
		have = math.floor(qty * ratio) if ratio < 1 else math.ceil(qty * ratio)
		if have > 0:
			lines.append({"item_code": item, "qty": have, "t_warehouse": "Stores - " + D.ABBR, "basic_rate": frappe.db.get_value("Item", item, "standard_rate") or 1})
	se = frappe.get_doc({"doctype": "Stock Entry", "stock_entry_type": "Material Receipt", "purpose": "Material Receipt", "company": company, "remarks": "DEMO opening stock", "items": lines})
	se.insert(ignore_permissions=True)
	se.submit()
	log("opening stock: {0} items received".format(len(lines)))


def shortage_table(sid):
	from construction_boq.utils import procurement as proc
	kind = "Sales Order" if sid.startswith("DEMO-SO") else "Estimate"
	return proc.shortage_report(kind, sid)["rows"]


def material_requests(company, projs):
	from construction_boq.utils import procurement as proc
	out = {}
	for src, kind, state in D.MR_PLAN:
		title = "DEMO MR for {0}".format(src)
		name = frappe.db.get_value("Material Request", {"title": title})
		if not name:
			rows = proc.shortage_report(kind, src)["rows"]
			if not rows:
				continue
			pid = (frappe.db.get_value("Sales Order", src, "project") if kind == "Sales Order"
				else projs[frappe.db.get_value("Estimate", src, "project_title").split(" | ")[0]])
			wo = frappe.db.get_value("Work Order", {"sales_order": src}) if kind == "Sales Order" else None
			mr = frappe.get_doc({"doctype": "Material Request", "material_request_type": "Purchase", "company": company, "title": title, "work_order": wo,
				"schedule_date": add_days(nowdate(), 14), "transaction_date": nowdate(),
				"items": [{"item_code": r["item_code"], "qty": math.ceil(r["to_order"] * 100) / 100, "uom": r["uom"], "schedule_date": add_days(nowdate(), 14), "warehouse": "Stores - " + D.ABBR,
					"project": pid, "sales_order": src if kind == "Sales Order" else None,
					"description": "Required {0} / available {1} / shortage {2} ({3})".format(round(r.get("required", 0), 3), round(r.get("available", 0), 3), round(r["to_order"], 3), src)} for r in rows]})
			mr.insert(ignore_permissions=True)
			mr.submit()
			name = mr.name
		out[src] = (name, state)
	log("material requests: {0}".format(", ".join(v[0] for v in out.values())))
	return out


def purchase(company, mrs):
	"""Purchase Orders per supplier for the ordered / received Requests, and Purchase Receipts for the received ones."""
	from erpnext.buying.doctype.purchase_order.purchase_order import make_purchase_receipt
	for src, (mr_name, state) in mrs.items():
		if state == "pending" or frappe.db.exists("Purchase Order Item", {"material_request": mr_name, "docstatus": 1}):
			continue
		mr = frappe.get_doc("Material Request", mr_name)
		from erpnext.stock.doctype.material_request.material_request import make_purchase_order
		sups = {}
		for it in mr.items:
			sup = frappe.db.get_value("Item Supplier", {"parent": it.item_code}, "supplier") or D.SUPPLIERS[4]
			sups.setdefault(sup, []).append(it.name)
		for sup, row_names in sups.items():
			po = make_purchase_order(mr.name)  # maps every open row with the exact requested quantity
			po.supplier = sup
			po.set("items", [r for r in po.items if r.material_request_item in row_names])
			for r in po.items:
				r.warehouse = "Stores - " + D.ABBR
				r.rate = frappe.db.get_value("Item", r.item_code, "standard_rate") or 1
			po.schedule_date = mr.schedule_date
			po.insert(ignore_permissions=True)
			po.submit()
			if state == "received":
				pr = make_purchase_receipt(po.name)
				pr.insert(ignore_permissions=True)
				pr.submit()
	log("purchase orders / receipts done")


# ------------------------------------------------------------------ production
JC_PLAN = {  # Work Order index (creation order) -> number of operations to complete (None = all); rejected qty on the Final Fabrication card
	0: None, 1: 4, 2: 1, 3: None, 4: None}
OP_ORDER = ["Profile Cutting", "Glass Processing", "Hardware Preparation", "Frame Assembly", "Glass Installation", "Final Fabrication"]
SUBMIT_WOS = 5                                            # the 6th Work Order stays Draft (planned)


def work_order_names():
	return frappe.get_all("Work Order", filters={"sales_order": ["like", "DEMO-SO-%"], "docstatus": ["<", 2]}, pluck="name", order_by="creation asc, name asc")


def submit_work_orders():
	"""Submit the Work Orders; the Job Cards are created by the app's on-submit hook."""
	names = work_order_names()
	for n in names[:SUBMIT_WOS]:
		wo = frappe.get_doc("Work Order", n)
		if wo.docstatus == 0:
			wo.submit()
	log("work orders submitted: {0}, job cards: {1}".format(min(SUBMIT_WOS, len(names)), frappe.db.count("Job Card", {"work_order": ["in", names]})))


def _employee_for(operation):
	emps = frappe.get_all("Employee", filters={"first_name": ["like", "DEMO %"]}, pluck="name", order_by="name")
	return emps[sum(map(ord, operation)) % len(emps)]


def complete_job_cards():
	"""Time logs with completed / rejected quantities. Progress differs per Work Order so the shop floor shows every status."""
	from frappe.utils import add_to_date, now_datetime
	names = work_order_names()
	base = add_to_date(now_datetime(), days=-12)
	for idx, wo_name in enumerate(names[:SUBMIT_WOS]):
		limit = JC_PLAN.get(idx)
		cards = frappe.get_all("Job Card", filters={"work_order": wo_name, "docstatus": ["<", 2]}, fields=["name", "operation", "for_quantity", "docstatus", "total_completed_qty"], order_by="creation asc, name asc")
		cards.sort(key=lambda c: OP_ORDER.index(c.operation) if c.operation in OP_ORDER else 99)
		for k, c in enumerate(cards):
			if (limit is not None and k >= limit) or c.docstatus == 1:
				continue
			jc = frappe.get_doc("Job Card", c.name)
			start = add_to_date(base, days=idx, hours=k * 2)
			reject = 1 if (idx == 0 and c.operation == "Final Fabrication") else 0
			emp = _employee_for(c.operation)
			jc.set("employee", [{"employee": emp}])
			jc.set("time_logs", [])
			jc.append("time_logs", {"from_time": start, "to_time": add_to_date(start, hours=1, minutes=30), "completed_qty": flt(jc.for_quantity) - reject, "employee": emp})
			jc.process_loss_qty = reject
			jc.save(ignore_permissions=True)
			jc.submit()
	log("job cards completed")


def _top_up(se):
	"""Materials the Sales Orders share were requested per order, so the stock can run short once several Work Orders issue.
	A Material Receipt (late supplier deliveries) covers the difference, at the Item's standard rate."""
	from erpnext.stock.utils import get_stock_balance
	short = {}
	for r in se.items:
		have = flt(get_stock_balance(r.item_code, r.s_warehouse))
		need = flt(r.qty) + short.get(r.item_code, 0)
		if need > have:
			short[r.item_code] = need - have
	if not short:
		return
	rc = frappe.get_doc({"doctype": "Stock Entry", "stock_entry_type": "Material Receipt", "purpose": "Material Receipt", "company": se.company, "remarks": "DEMO late supplier receipts",
		"items": [{"item_code": i, "qty": math.ceil(q * 100) / 100, "t_warehouse": "Stores - " + D.ABBR, "basic_rate": frappe.db.get_value("Item", i, "standard_rate") or 1}
			for i, q in short.items()]})
	rc.insert(ignore_permissions=True)
	rc.submit()


def manufacture():
	"""Material Transfer for Manufacture and Manufacture Stock Entries. Finished goods only for Work Orders whose Job Cards are all complete."""
	from erpnext.manufacturing.doctype.work_order.work_order import make_stock_entry
	names = work_order_names()
	for idx, n in enumerate(names[:SUBMIT_WOS]):
		wo = frappe.get_doc("Work Order", n)
		if idx not in (0, 1, 3, 4):
			continue                                                  # WO 3 (casement) and WO 6 (curtain wall B) stay un-started
		if flt(wo.material_transferred_for_manufacturing) < flt(wo.qty):
			se = frappe.get_doc(make_stock_entry(n, "Material Transfer for Manufacture", wo.qty))
			for r in se.items:
				r.s_warehouse = r.s_warehouse or "Stores - " + D.ABBR
			_top_up(se)
			se.insert(ignore_permissions=True)
			se.submit()
		if idx != 1:           # WO 2 stays in process: its Frame Assembly inspection failed
			cards = frappe.get_all("Job Card", filters={"work_order": n, "docstatus": 1}, fields=["total_completed_qty"])
			done = min([flt(c.total_completed_qty) for c in cards] or [0])
			qty = min(done, flt(wo.qty)) - flt(wo.produced_qty)
			if qty > 0:
				se = frappe.get_doc(make_stock_entry(n, "Manufacture", qty))
				se.insert(ignore_permissions=True)
				se.submit()
	log("stock entries: transfers and manufacture done")


CUTTING_PLANS = [  # (design key, units, use remnants) - the 2nd plan can use the offcuts the 1st one released
	("SLD", 24, 0), ("CSM", 16, 0), ("CW", 4, 0), ("SLD", 4, 1)]      # the 4th plan (second sliding batch) cuts from the offcuts the first one released


def cutting_plans(company, designs):
	for key, units, remnants in CUTTING_PLANS:
		pd = designs[key]
		if frappe.db.exists("Cutting Plan", {"product_design": pd, "units": units, "company": company, "status": ["!=", "Cancelled"]}):
			continue
		log("remnants available for plan {0}: {1}".format(key, frappe.db.count("Profile Remnant", {"status": "Available", "company": company})))
		plan = frappe.get_doc({"doctype": "Cutting Plan", "product_design": pd, "units": units, "company": company, "use_remnants": remnants,
			"end_trim_mm": 10, "min_remnant_mm": 300})
		plan.insert(ignore_permissions=True)
		plan.generate()
		plan.reload()
		plan.release()
		log("cutting plan {0}: {1} new bars, {2} from remnants, utilisation {3}%".format(plan.name, plan.stock_bars, plan.remnant_bars, plan.utilisation_percent))
	log("cutting plans: {0}".format(", ".join(frappe.get_all("Cutting Plan", filters={"company": company}, pluck="name"))))


def _inspect(jc, scenario, note):
	from construction_boq.utils import production
	if frappe.db.exists("Fabrication Inspection", {"job_card": jc}):
		return
	ins = frappe.get_doc("Fabrication Inspection", production.make_inspection(jc))
	ins.inspection_date = nowdate()
	for r in ins.readings:
		r.result = "Pass"
		if r.check_type == "Measurement":
			r.actual = flt(r.expected) + 1
			r.result = ""
	if scenario == "pending":
		next(r for r in ins.readings if r.check_name == "Glass fitting").result = ""
	elif scenario == "fail":
		bad = next(r for r in ins.readings if r.check_name == "Joint quality")
		bad.result, bad.corrective_action = "Fail", "Re-weld corner joint and re-run the assembly check"
	elif scenario == "rework":
		bad = next(r for r in ins.readings if r.check_name == "Surface finish")
		bad.result, bad.corrective_action = "Fail", "Rework: re-polish the scratched section"
		ins.rejected_qty = 1
	elif scenario == "reject":
		ins.rejected_qty = 1
	ins.save(ignore_permissions=True)
	if scenario == "rework":                                      # the rework is done and the inspection repeated
		for r in ins.readings:
			if r.result == "Fail":
				r.result, r.corrective_action = "Pass", (r.corrective_action or "") + " - done and re-inspected"
		ins.save(ignore_permissions=True)


INSPECTIONS = [  # (Work Order index, operation, scenario)
	(0, "Profile Cutting", "pass"), (0, "Frame Assembly", "pass"), (0, "Glass Installation", "pass"), (0, "Final Fabrication", "reject"),
	(1, "Profile Cutting", "pass"), (1, "Frame Assembly", "fail"),
	(3, "Frame Assembly", "pass"), (3, "Glass Installation", "pending"), (3, "Final Fabrication", "pass"),
	(4, "Frame Assembly", "rework"), (4, "Final Fabrication", "pass"),
	(2, "Profile Cutting", "pass")]


def inspections():
	names = work_order_names()
	for idx, op, scenario in INSPECTIONS:
		jc = frappe.db.get_value("Job Card", {"work_order": names[idx], "operation": op, "docstatus": 1})
		if jc:
			_inspect(jc, scenario, "")
	log("fabrication inspections: {0}".format(frappe.db.count("Fabrication Inspection", {"work_order": ["in", names]})))


DELIVERIES = [("DEMO-SO-001", 0), ("DEMO-SO-002", 0), ("DEMO-SO-003", 0)]      # (Sales Order, index of the Work Order line that ships)
BLOCKED_DEMO = []


def deliveries(company):
	"""Delivery Notes through the QC gate, which is enabled for the demo (BOQ Settings > Require QC before dispatch)."""
	from erpnext.selling.doctype.sales_order.sales_order import make_delivery_note
	frappe.db.set_single_value("BOQ Settings", "require_qc_before_dispatch", 1)
	for so_name, _n in DELIVERIES:
		if frappe.db.exists("Delivery Note Item", {"against_sales_order": so_name, "docstatus": 1}):
			continue
		so = frappe.get_doc("Sales Order", so_name)
		lines = [i.name for i in so.items if frappe.db.get_value("Work Order", {"sales_order_item": i.name, "docstatus": 1}, "produced_qty")
			and frappe.db.exists("Fabrication Inspection", {"work_order": frappe.db.get_value("Work Order", {"sales_order_item": i.name, "docstatus": 1}), "status": "Passed"})]
		dn = make_delivery_note(so_name)
		dn.set("items", [i for i in dn.items if i.so_detail in lines[:1]])
		if not dn.items:
			continue
		for r in dn.items:                                           # ship what the Work Order actually produced (rejected units stay behind)
			r.qty = min(flt(r.qty), flt(frappe.db.get_value("Work Order", {"sales_order_item": r.so_detail, "docstatus": 1}, "produced_qty")))
		dn.posting_date = nowdate()
		dn.insert(ignore_permissions=True)
		dn.submit()
	log("delivery notes: {0}".format(", ".join(frappe.get_all("Delivery Note", filters={"company": company, "docstatus": 1}, pluck="name"))))


def installation_notes(company):
	"""One signed-off installation, one with an open snag (blocked from submit), one still in progress."""
	from erpnext.stock.doctype.delivery_note.delivery_note import make_installation_note
	dns = frappe.get_all("Delivery Note", filters={"company": company, "docstatus": 1}, pluck="name", order_by="creation asc")
	plan = ["signed", "snag", "progress"]
	for dn, mode in zip(dns, plan):
		if frappe.db.exists("Installation Note Item", {"prevdoc_docname": dn}):
			continue
		note = make_installation_note(dn)
		note.inst_date = nowdate()
		note.insert(ignore_permissions=True)
		for k, c in enumerate(note.installation_checks):
			if mode == "signed":
				c.result, c.remarks = "Pass", "Checked on site"
			elif mode == "snag":
				c.result = "Pass"
				if c.check_name == "Sealant and gaskets complete":
					c.result, c.remarks = "Fail", "SNAG-01: silicone gap at the east mullion joint, re-seal and re-check"
				if c.check_name == "Hardware operation smooth":
					c.result, c.remarks = "Fail", "SNAG-02: handle on window W-07 binds, adjust the keeper"
			elif k < 3:
				c.result, c.remarks = "Pass", "Checked on site"
		if mode == "signed":
			note.customer_signoff_by, note.customer_signoff_date = "Site engineer, ABC Infrastructure Pvt Ltd", nowdate()
			note.remarks = "Installation complete. No snags. Customer inspection done and signed."
			note.save(ignore_permissions=True)
			note.submit()
		else:
			note.remarks = ("Open snag list: SNAG-01 sealant, SNAG-02 hardware. Rectification scheduled; reinspect, then customer sign-off." if mode == "snag"
				else "Installation in progress. Remaining checks and customer inspection pending.")
			note.save(ignore_permissions=True)
	log("installation notes: {0}".format(", ".join(frappe.get_all("Installation Note", filters={"company": company}, pluck="name"))))
