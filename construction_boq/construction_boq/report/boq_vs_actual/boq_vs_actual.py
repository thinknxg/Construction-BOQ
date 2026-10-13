import frappe
from frappe.utils import flt


def execute(filters=None):
	filters = filters or {}
	conditions = ["b.docstatus < 2"]
	values = {}

	if filters.get("boq"):
		conditions.append("b.name=%(boq)s")
		values["boq"] = filters["boq"]
	if filters.get("project"):
		conditions.append("b.project=%(project)s")
		values["project"] = filters["project"]

	where = "where " + " and ".join(conditions)

	columns = [
		{"label": "BOQ", "fieldname": "boq", "fieldtype": "Link", "options": "BOQ", "width": 120},
		{"label": "Item", "fieldname": "item_code", "fieldtype": "Link", "options": "Item", "width": 120},
		{"label": "Description", "fieldname": "description", "fieldtype": "Data", "width": 180},
		{"label": "UOM", "fieldname": "uom", "fieldtype": "Link", "options": "UOM", "width": 70},
		{"label": "BOQ Qty", "fieldname": "boq_qty", "fieldtype": "Float", "width": 90},
		{"label": "BOQ Rate", "fieldname": "boq_rate", "fieldtype": "Currency", "width": 100},
		{"label": "Budget Amount", "fieldname": "budget_amount", "fieldtype": "Currency", "width": 120},
		{"label": "Actual Cost", "fieldname": "actual_cost", "fieldtype": "Currency", "width": 120},
		{"label": "Variance", "fieldname": "variance", "fieldtype": "Currency", "width": 110},
		{"label": "% Used", "fieldname": "percent_used", "fieldtype": "Percent", "width": 90},
	]

	rows = frappe.db.sql(
		f"""select b.name as boq, i.item_code, i.description, i.uom,
			i.quantity as boq_qty, i.rate as boq_rate, i.amount as budget_amount,
			i.consumed_qty, i.actual_invoiced_amount
		from `tabBOQ Item` i
		inner join `tabBOQ` b on b.name = i.parent
		{where}
		order by b.name, i.idx""",
		values,
		as_dict=True,
	)

	data = []
	for r in rows:
		stock_cost = flt(r.consumed_qty) * flt(r.boq_rate)
		invoiced = flt(r.actual_invoiced_amount)
		actual_cost = stock_cost + invoiced
		budget = flt(r.budget_amount)
		variance = budget - actual_cost
		percent_used = (actual_cost / budget * 100.0) if budget else 0
		data.append({
			"boq": r.boq, "item_code": r.item_code, "description": r.description, "uom": r.uom,
			"boq_qty": r.boq_qty, "boq_rate": r.boq_rate, "budget_amount": budget,
			"actual_cost": actual_cost, "variance": variance, "percent_used": percent_used,
		})
	return columns, data
