"""Remove the demo dataset again:  bench --site <site> execute construction_boq.demo.reset.run [--kwargs '{"masters": 1}']

Scope is strictly the demo data:
  * transactions of the demo Company ("NXG Demo Fabricators")
  * records whose name is DEMO-... (Projects, Estimates, Quotations, Sales Orders, templates, masters)
  * Product Designs whose title is one of the demo designs
Nothing else is touched, and nothing is deleted when another (non-demo) record still links to it: the link check of the app / framework
stays in force and the record is reported as kept. Submitted documents are cancelled first, newest first, so the reverse dependency order holds.
Default keeps the demo masters (Items, Profiles, Customers, ...); `masters=1` removes those too (still only DEMO-named ones)."""
import frappe

from construction_boq.demo import data as D


def _names(doctype, filters=None, or_filters=None):
	if not frappe.db.exists("DocType", doctype):
		return []
	return frappe.get_all(doctype, filters=filters or {}, or_filters=or_filters or {}, pluck="name", order_by="creation desc, name desc")


LEDGERS = ("GL Entry", "Payment Ledger Entry", "Stock Ledger Entry", "Repost Item Valuation")


def _purge_ledgers(voucher_no):
	"""A cancelled voucher leaves its original and its reversing ledger rows behind (net zero), and they block the delete.
	Only the rows of this demo voucher are removed, as thinkNXG ERP's own company-transaction deletion does."""
	for dt in LEDGERS:
		if frappe.db.exists("DocType", dt):
			frappe.db.delete(dt, {"voucher_no": voucher_no})


def _drop(doctype, name, kept):
	"""Cancel (when submitted) and delete one document. The cancel stands even if the delete is refused, so the next pass can finish once
	the documents that still link to it are gone; a document that stays referenced is kept and reported."""
	doc = frappe.get_doc(doctype, name)
	try:
		if doc.docstatus == 1:
			frappe.db.savepoint("demo_cancel")
			try:
				doc.cancel()
			except Exception as e:
				frappe.db.rollback(save_point="demo_cancel")
				raise
		elif doctype == "Cutting Plan" and doc.status == "Released":
			doc.cancel_plan()
	except Exception as e:
		kept[(doctype, name)] = "cancel refused: " + str(e).split("<br>")[0][:150]
		return False
	frappe.db.savepoint("demo_delete")
	try:
		if doc.docstatus == 2:
			_purge_ledgers(name)
		frappe.delete_doc(doctype, name, ignore_permissions=True, force=False, delete_permanently=True)
		return True
	except Exception as e:
		frappe.db.rollback(save_point="demo_delete")
		kept[(doctype, name)] = str(e).split("<br>")[0][:150]
		return False


def _plan(masters):
	company = frappe.db.get_value("Company", {"company_name": D.COMPANY})
	designs = _names("Product Design", {"design_title": ["in", [d[0] for d in D.DESIGNS.values()]]})
	estimates = _names("Estimate", {"name": ["like", "DEMO-EST-%"]})
	wos = _names("Work Order", {"company": company}) if company else []
	c = {"company": company} if company else {"name": "-"}
	plan = [
		("Installation Note", c), ("Delivery Note", c),
		("Fabrication Inspection", {"work_order": ["in", wos or ["-"]]}),
		("Cutting Plan", None), ("Profile Remnant", {"company": company or "-"}),
		("Stock Entry", c), ("Job Card", {"work_order": ["in", wos or ["-"]]}), ("Work Order", c),
		("Purchase Receipt", c), ("Purchase Invoice", c), ("Purchase Order", c), ("Material Request", c), ("Stock Reconciliation", c),
		("Sales Invoice", c), ("BOM", c), ("Sales Order", c), ("Quotation", c),
		("Drawing Approval", {"product_design": ["in", designs or ["-"]]}),
		("Engineering Document", {"project": ["like", "DEMO-PRJ-%"]}),
		("Product Costing", {"product_design": ["in", designs or ["-"]]}),
		("Estimate", {"name": ["like", "DEMO-EST-%"]}),
		("Works Profile Template", {"template_name": ["in", list(D.TEMPLATES)]}),
		("Product Design", {"name": ["in", designs or ["-"]]}),
		("Project", {"name": ["like", "DEMO-PRJ-%"]}),
	]
	if masters:
		plan += [("Window Pricing Rule", {"rule_name": ["like", "DEMO %"]}), ("Fabrication Rule", {"rule_name": ["like", "DEMO %"]}),
			("Item Price", {"price_list": ["like", "DEMO %"]}), ("Price List", {"name": ["like", "DEMO %"]}),
			("Employee", {"first_name": ["like", "DEMO %"]}), ("Item", {"name": ["like", "DEMO-%"]}),
			("Profile", {"name": ["like", "DEMO-%"]}), ("Profile System", {"name": ["like", "DEMO %"]}), ("Customer", {"customer_name": ["in", D.CUSTOMERS]}),
			("Supplier", {"supplier_name": ["in", D.SUPPLIERS]})]
	return plan, estimates, designs


def run(masters=0):
	plan, estimates, designs = _plan(int(masters))
	company = frappe.db.get_value("Company", {"company_name": D.COMPANY})
	kept, gone = {}, {}
	pending = []
	for doctype, filters in plan:
		if doctype == "Cutting Plan":
			names = _names(doctype, or_filters={"product_design": ["in", designs or ["-"]], "estimate": ["in", estimates or ["-"]]})
		else:
			names = _names(doctype, filters)
		pending += [(doctype, n) for n in names]
	# several passes: a document can only go once what links to it has gone
	for _ in range(6):
		progressed = False
		kept.clear()
		still = []
		for doctype, name in pending:
			if frappe.db.exists(doctype, name):
				if _drop(doctype, name, kept):
					gone[doctype] = gone.get(doctype, 0) + 1
					progressed = True
				else:
					still.append((doctype, name))
		pending = still
		if not pending or not progressed:
			break
	frappe.db.commit()
	print("removed: " + (", ".join("{0} {1}".format(v, k) for k, v in gone.items()) or "nothing"))
	for (dt, n), why in list(kept.items())[:10]:
		print("kept {0} {1}: {2}".format(dt, n, why))
	return {"removed": gone, "kept": {"{0} {1}".format(*k): v for k, v in kept.items()}}
