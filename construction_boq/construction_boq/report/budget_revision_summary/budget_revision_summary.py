import frappe
from frappe import _
from frappe.utils import flt


def execute(filters=None):
	filters = frappe._dict(filters or {})
	conditions = {"docstatus": ["<", 2]}
	for key in ("project", "company", "reason_category", "status"):
		if filters.get(key):
			conditions[key] = filters.get(key)
	if filters.from_date and filters.to_date:
		conditions["revision_date"] = ["between", [filters.from_date, filters.to_date]]

	revs = frappe.get_all("Project Budget Revision", filters=conditions, fields=[
		"name", "project", "project_budget", "revision_no", "revision_date", "status", "reason_category",
		"variation_reference", "current_total", "revised_total", "net_change", "net_change_percent",
		"total_increase", "total_decrease", "revision_type", "approved_by",
	], order_by="project, revision_date, revision_no")

	columns = [
		{"label": _("Revision"), "fieldname": "name", "fieldtype": "Link", "options": "Project Budget Revision", "width": 140},
		{"label": _("Project"), "fieldname": "project", "fieldtype": "Link", "options": "Project", "width": 130},
		{"label": _("Rev No"), "fieldname": "revision_no", "fieldtype": "Int", "width": 70},
		{"label": _("Date"), "fieldname": "revision_date", "fieldtype": "Date", "width": 95},
		{"label": _("Status"), "fieldname": "status", "fieldtype": "Data", "width": 120},
		{"label": _("Reason"), "fieldname": "reason_category", "fieldtype": "Data", "width": 130},
		{"label": _("Variation Ref"), "fieldname": "variation_reference", "fieldtype": "Data", "width": 110},
		{"label": _("Type"), "fieldname": "revision_type", "fieldtype": "Data", "width": 100},
		{"label": _("Before"), "fieldname": "current_total", "fieldtype": "Currency", "width": 120},
		{"label": _("After"), "fieldname": "revised_total", "fieldtype": "Currency", "width": 120},
		{"label": _("Increases"), "fieldname": "total_increase", "fieldtype": "Currency", "width": 110},
		{"label": _("Decreases"), "fieldname": "total_decrease", "fieldtype": "Currency", "width": 110},
		{"label": _("Net Change"), "fieldname": "net_change", "fieldtype": "Currency", "width": 115},
		{"label": _("Net %"), "fieldname": "net_change_percent", "fieldtype": "Percent", "width": 75},
		{"label": _("Approved By"), "fieldname": "approved_by", "fieldtype": "Link", "options": "User", "width": 130},
	]

	approved = [r for r in revs if r.status == "Approved"]
	by_reason = {}
	for r in approved:
		by_reason[r.reason_category] = by_reason.get(r.reason_category, 0) + flt(r.net_change)
	chart = {
		"data": {"labels": list(by_reason), "datasets": [{"name": _("Net Change"), "values": list(by_reason.values())}]},
		"type": "bar", "colors": ["#ff9f43"],
	} if by_reason else None

	summary = [
		{"label": _("Approved Revisions"), "value": len(approved), "datatype": "Int", "indicator": "Blue"},
		{"label": _("Net Approved Change"), "value": sum(flt(r.net_change) for r in approved), "datatype": "Currency",
		 "indicator": "Orange"},
		{"label": _("Pending Approval"), "value": sum(1 for r in revs if r.status == "Pending Approval"),
		 "datatype": "Int", "indicator": "Orange"},
		{"label": _("Pending Net Change"), "value": sum(flt(r.net_change) for r in revs if r.status == "Pending Approval"),
		 "datatype": "Currency", "indicator": "Grey"},
	]
	return columns, revs, None, chart, summary
