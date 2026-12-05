import frappe
from frappe import _
from frappe.utils import cint, flt, getdate, nowdate

COLUMNS = [
	{"fieldname": "work_order", "label": _("Work Order"), "fieldtype": "Link", "options": "Work Order", "width": 140},
	{"fieldname": "product_design", "label": _("Product Design"), "fieldtype": "Link", "options": "Product Design", "width": 130},
	{"fieldname": "production_item", "label": _("Item"), "fieldtype": "Link", "options": "Item", "width": 140},
	{"fieldname": "status", "label": _("Status"), "fieldtype": "Data", "width": 100},
	{"fieldname": "qty", "label": _("Qty"), "fieldtype": "Float", "width": 70},
	{"fieldname": "produced_qty", "label": _("Produced"), "fieldtype": "Float", "width": 80},
	{"fieldname": "progress", "label": _("Progress %"), "fieldtype": "Percent", "width": 90},
	{"fieldname": "job_cards", "label": _("Job Cards"), "fieldtype": "Int", "width": 80},
	{"fieldname": "jobs_done", "label": _("Completed"), "fieldtype": "Int", "width": 80},
	{"fieldname": "failed_inspections", "label": _("Failed QC"), "fieldtype": "Int", "width": 80},
	{"fieldname": "planned_end_date", "label": _("Planned End"), "fieldtype": "Datetime", "width": 130},
	{"fieldname": "delayed", "label": _("Delayed"), "fieldtype": "Check", "width": 70},
]


def execute(filters=None):
	f = frappe._dict(filters or {})
	cond = {"docstatus": ["<", 2], "product_design": f.product_design or ["is", "set"]}
	if f.company:
		cond["company"] = f.company
	if f.status:
		cond["status"] = f.status
	wos = frappe.get_all("Work Order", filters=cond, fields=["name", "product_design", "production_item", "status", "qty", "produced_qty", "planned_end_date"], order_by="creation desc")
	names = [w.name for w in wos] or [""]
	cards = {}
	for c in frappe.get_all("Job Card", filters={"work_order": ["in", names], "docstatus": ["<", 2]}, fields=["work_order", "status"]):
		a = cards.setdefault(c.work_order, [0, 0])
		a[0] += 1
		a[1] += 1 if c.status == "Completed" else 0
	failed = {}
	for i in frappe.get_all("Fabrication Inspection", filters={"work_order": ["in", names], "status": "Failed"}, fields=["work_order"]):
		failed[i.work_order] = failed.get(i.work_order, 0) + 1
	today, rows = getdate(nowdate()), []
	for w in wos:
		total, done = cards.get(w.name, [0, 0])
		open_wo = w.status not in ("Completed", "Stopped", "Closed", "Cancelled")
		rows.append({
			"work_order": w.name, "product_design": w.product_design, "production_item": w.production_item, "status": w.status,
			"qty": w.qty, "produced_qty": w.produced_qty, "progress": round(flt(w.produced_qty) / flt(w.qty) * 100, 1) if flt(w.qty) else 0,
			"job_cards": total, "jobs_done": done, "failed_inspections": failed.get(w.name, 0), "planned_end_date": w.planned_end_date,
			"delayed": 1 if open_wo and w.planned_end_date and getdate(w.planned_end_date) < today else 0})
	return COLUMNS, rows
