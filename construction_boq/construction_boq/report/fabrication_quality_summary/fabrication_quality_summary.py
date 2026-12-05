import frappe
from frappe import _

from construction_boq.utils.quality_summary import summarise

COLUMNS = [
	{"fieldname": "product_design", "label": _("Product Design"), "fieldtype": "Link", "options": "Product Design", "width": 160},
	{"fieldname": "inspections", "label": _("Inspections"), "fieldtype": "Int", "width": 90},
	{"fieldname": "passed", "label": _("Passed"), "fieldtype": "Int", "width": 80},
	{"fieldname": "failed", "label": _("Failed"), "fieldtype": "Int", "width": 80},
	{"fieldname": "open", "label": _("Open"), "fieldtype": "Int", "width": 80},
	{"fieldname": "inspected_qty", "label": _("Inspected Qty"), "fieldtype": "Float", "width": 100},
	{"fieldname": "rejected_qty", "label": _("Rejected Qty"), "fieldtype": "Float", "width": 100},
	{"fieldname": "rejection_percent", "label": _("Rejection %"), "fieldtype": "Percent", "width": 100},
]


def execute(filters=None):
	f = frappe._dict(filters or {})
	cond = {}
	if f.from_date and f.to_date:
		cond["inspection_date"] = ["between", [f.from_date, f.to_date]]
	rows = frappe.get_all("Fabrication Inspection", filters=cond, fields=["product_design", "status", "inspected_qty", "rejected_qty"])
	return COLUMNS, summarise(rows)
