import frappe
from frappe import _

COLUMNS = [
	{"fieldname": "estimate", "label": _("Estimate"), "fieldtype": "Link", "options": "Estimate", "width": 140},
	{"fieldname": "project_title", "label": _("Project"), "fieldtype": "Data", "width": 160},
	{"fieldname": "grand_total", "label": _("Estimate Total"), "fieldtype": "Currency", "width": 120},
	{"fieldname": "quotations", "label": _("Quotations"), "fieldtype": "Int", "width": 90},
	{"fieldname": "sales_orders", "label": _("Sales Orders"), "fieldtype": "Int", "width": 90},
	{"fieldname": "work_orders", "label": _("Work Orders"), "fieldtype": "Int", "width": 90},
	{"fieldname": "work_orders_done", "label": _("Completed"), "fieldtype": "Int", "width": 90},
	{"fieldname": "delivery_notes", "label": _("Delivery Notes"), "fieldtype": "Int", "width": 100},
]


def execute(filters=None):
	f = frappe._dict(filters or {})
	ests = frappe.get_all("Estimate", filters={"customer": f.customer} if f.customer else {}, fields=["name", "project_title", "grand_total"], order_by="creation desc", limit=500)
	if not ests:
		return COLUMNS, []
	enames = [e.name for e in ests]
	quote_of = {}  # quotation -> estimate
	for q in frappe.get_all("Quotation", filters={"estimate": ["in", enames], "docstatus": ["<", 2]}, fields=["name", "estimate"]):
		quote_of[q.name] = q.estimate
	so_of = {}  # sales order -> estimate
	if quote_of:
		for r in frappe.get_all("Sales Order Item", filters={"prevdoc_docname": ["in", list(quote_of)], "docstatus": ["<", 2]}, fields=["parent", "prevdoc_docname"]):
			so_of[r.parent] = quote_of[r.prevdoc_docname]
	wo, done, dn = {}, {}, {}
	if so_of:
		for w in frappe.get_all("Work Order", filters={"sales_order": ["in", list(so_of)], "docstatus": ["<", 2]}, fields=["sales_order", "status"]):
			e = so_of[w.sales_order]
			wo[e] = wo.get(e, 0) + 1
			done[e] = done.get(e, 0) + (1 if w.status == "Completed" else 0)
		seen = set()
		for r in frappe.get_all("Delivery Note Item", filters={"against_sales_order": ["in", list(so_of)], "docstatus": ["<", 2]}, fields=["parent", "against_sales_order"]):
			if (r.parent, so_of[r.against_sales_order]) not in seen:
				seen.add((r.parent, so_of[r.against_sales_order]))
				dn[so_of[r.against_sales_order]] = dn.get(so_of[r.against_sales_order], 0) + 1
	count = lambda m, e: sum(1 for v in m.values() if v == e)
	return COLUMNS, [{"estimate": e.name, "project_title": e.project_title, "grand_total": e.grand_total, "quotations": count(quote_of, e.name),
		"sales_orders": count(so_of, e.name), "work_orders": wo.get(e.name, 0), "work_orders_done": done.get(e.name, 0), "delivery_notes": dn.get(e.name, 0)} for e in ests]
