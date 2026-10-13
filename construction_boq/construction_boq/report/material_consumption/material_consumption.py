import frappe
from frappe.utils import flt


def execute(filters=None):
	filters = filters or {}
	conditions = ["b.docstatus < 2"]
	values = {}
	if filters.get("boq"):
		conditions.append("b.name=%(boq)s")
		values["boq"] = filters["boq"]
	where = "where " + " and ".join(conditions)

	columns = [
		{"label": "BOQ", "fieldname": "boq", "fieldtype": "Link", "options": "BOQ", "width": 120},
		{"label": "Item", "fieldname": "item_code", "fieldtype": "Link", "options": "Item", "width": 140},
		{"label": "UOM", "fieldname": "uom", "fieldtype": "Link", "options": "UOM", "width": 80},
		{"label": "Required Qty", "fieldname": "required_qty", "fieldtype": "Float", "width": 110},
		{"label": "Consumed Qty", "fieldname": "consumed_qty", "fieldtype": "Float", "width": 110},
		{"label": "Balance Qty", "fieldname": "balance_qty", "fieldtype": "Float", "width": 110},
		{"label": "% Consumed", "fieldname": "percent_consumed", "fieldtype": "Percent", "width": 100},
	]

	rows = frappe.db.sql(
		f"""select b.name as boq, i.item_code, i.uom, i.required_qty, i.consumed_qty, i.balance_qty
		from `tabBOQ Item` i inner join `tabBOQ` b on b.name = i.parent
		{where}
		order by b.name, i.idx""",
		values,
		as_dict=True,
	)
	data = []
	for r in rows:
		r["percent_consumed"] = (flt(r.consumed_qty) / flt(r.required_qty) * 100.0) if r.required_qty else 0
		data.append(r)
	return columns, data
