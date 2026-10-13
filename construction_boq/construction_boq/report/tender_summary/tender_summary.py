import frappe
from frappe import _
from frappe.utils import flt

STATUSES = ["Draft", "Open", "Under Evaluation", "Awarded", "Cancelled"]


def execute(filters=None):
	filters = frappe._dict(filters or {})
	conditions = {}
	for key in ("company", "project", "status", "tender_type"):
		if filters.get(key):
			conditions[key] = filters.get(key)
	if filters.from_date and filters.to_date:
		conditions["creation"] = ["between", [filters.from_date, filters.to_date + " 23:59:59"]]

	tenders = frappe.get_all("Tender", filters=conditions, fields=[
		"name", "title", "tender_type", "project", "status", "submission_deadline", "estimated_value",
		"lowest_bid", "awarded_supplier", "awarded_amount", "savings_amount", "savings_percent", "purchase_order",
	], order_by="creation desc")

	counts = {}
	if tenders:
		for row in frappe.db.sql("""select parent,
				count(*) as invited,
				sum(bid_status = 'Submitted') as submitted
			from `tabTender Bidder` where parenttype='Tender' and parent in %s group by parent""",
			(tuple(t.name for t in tenders),), as_dict=True):
			counts[row.parent] = row

	data = []
	by_status = {s: 0.0 for s in STATUSES}
	for t in tenders:
		c = counts.get(t.name, frappe._dict(invited=0, submitted=0))
		data.append({**t, "invited": c.invited, "submitted": int(flt(c.submitted)),
					 "response_rate": (flt(c.submitted) / c.invited * 100.0) if c.invited else 0})
		by_status[t.status] = by_status.get(t.status, 0) + (flt(t.awarded_amount) if t.status == "Awarded" else flt(t.estimated_value))

	columns = [
		{"label": _("Tender"), "fieldname": "name", "fieldtype": "Link", "options": "Tender", "width": 130},
		{"label": _("Title"), "fieldname": "title", "fieldtype": "Data", "width": 180},
		{"label": _("Type"), "fieldname": "tender_type", "fieldtype": "Data", "width": 130},
		{"label": _("Project"), "fieldname": "project", "fieldtype": "Link", "options": "Project", "width": 120},
		{"label": _("Status"), "fieldname": "status", "fieldtype": "Data", "width": 120},
		{"label": _("Deadline"), "fieldname": "submission_deadline", "fieldtype": "Datetime", "width": 140},
		{"label": _("Invited"), "fieldname": "invited", "fieldtype": "Int", "width": 70},
		{"label": _("Bids"), "fieldname": "submitted", "fieldtype": "Int", "width": 60},
		{"label": _("Response %"), "fieldname": "response_rate", "fieldtype": "Percent", "width": 90},
		{"label": _("Estimated"), "fieldname": "estimated_value", "fieldtype": "Currency", "width": 120},
		{"label": _("Lowest Bid"), "fieldname": "lowest_bid", "fieldtype": "Currency", "width": 120},
		{"label": _("Awarded To"), "fieldname": "awarded_supplier", "fieldtype": "Link", "options": "Supplier", "width": 140},
		{"label": _("Awarded"), "fieldname": "awarded_amount", "fieldtype": "Currency", "width": 120},
		{"label": _("Savings"), "fieldname": "savings_amount", "fieldtype": "Currency", "width": 110},
		{"label": _("Savings %"), "fieldname": "savings_percent", "fieldtype": "Percent", "width": 85},
		{"label": _("Purchase Order"), "fieldname": "purchase_order", "fieldtype": "Link", "options": "Purchase Order", "width": 130},
	]

	chart = {
		"data": {"labels": STATUSES, "datasets": [{"name": _("Value"), "values": [by_status[s] for s in STATUSES]}]},
		"type": "bar", "colors": ["#5e64ff"],
	} if tenders else None

	awarded = [t for t in tenders if t.status == "Awarded"]
	awarded_value = sum(flt(t.awarded_amount) for t in awarded)
	awarded_estimate = sum(flt(t.estimated_value) for t in awarded)
	pipeline = sum(flt(t.estimated_value) for t in tenders if t.status in ("Open", "Under Evaluation"))
	summary = [
		{"label": _("Live Pipeline"), "value": pipeline, "datatype": "Currency", "indicator": "Blue"},
		{"label": _("Awarded Value"), "value": awarded_value, "datatype": "Currency", "indicator": "Green"},
		{"label": _("Savings on Awards"),
		 "value": ((awarded_estimate - awarded_value) / awarded_estimate * 100.0) if awarded_estimate else 0,
		 "datatype": "Percent", "indicator": "Green" if awarded_estimate >= awarded_value else "Red"},
		{"label": _("Tenders"), "value": len(tenders), "datatype": "Int", "indicator": "Grey"},
	]
	return columns, data, None, chart, summary
