import frappe


def execute(filters=None):
	filters = filters or {}
	conditions = []
	values = {}
	if filters.get("boq"):
		conditions.append("boq=%(boq)s")
		values["boq"] = filters["boq"]
	where = ("where " + " and ".join(conditions)) if conditions else ""

	columns = [
		{"label": "BOQ", "fieldname": "boq", "fieldtype": "Link", "options": "BOQ", "width": 120},
		{"label": "Item", "fieldname": "item_code", "fieldtype": "Link", "options": "Item", "width": 140},
		{"label": "Required", "fieldname": "required_qty", "fieldtype": "Float", "width": 90},
		{"label": "Requested", "fieldname": "requested_qty", "fieldtype": "Float", "width": 90},
		{"label": "Ordered", "fieldname": "ordered_qty", "fieldtype": "Float", "width": 90},
		{"label": "Received", "fieldname": "received_qty", "fieldtype": "Float", "width": 90},
		{"label": "Consumed", "fieldname": "consumed_qty", "fieldtype": "Float", "width": 90},
		{"label": "Balance", "fieldname": "balance_qty", "fieldtype": "Float", "width": 90},
	]

	data = frappe.db.sql(
		f"""select boq, item_code, required_qty, requested_qty, ordered_qty, received_qty, consumed_qty, balance_qty
		from `tabBOQ Procurement Tracker` {where}
		order by boq""",
		values,
		as_dict=True,
	)
	return columns, data
