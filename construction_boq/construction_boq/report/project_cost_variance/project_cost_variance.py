import frappe
from frappe.utils import flt


def execute(filters=None):
	columns = [
		{"label": "Project", "fieldname": "project", "fieldtype": "Link", "options": "Project", "width": 150},
		{"label": "Budget", "fieldname": "budget", "fieldtype": "Currency", "width": 130},
		{"label": "Actual", "fieldname": "actual", "fieldtype": "Currency", "width": 130},
		{"label": "Variance", "fieldname": "variance", "fieldtype": "Currency", "width": 130},
		{"label": "% Used", "fieldname": "percent_used", "fieldtype": "Percent", "width": 100},
	]

	rows = frappe.db.sql(
		"""select b.project as project,
			sum(i.amount) as budget,
			sum(ifnull(i.consumed_qty, 0) * ifnull(i.rate, 0) + ifnull(i.actual_invoiced_amount, 0)) as actual
		from `tabBOQ Item` i inner join `tabBOQ` b on b.name = i.parent
		where b.docstatus < 2 and b.project is not null and b.project != ''
		group by b.project""",
		as_dict=True,
	)

	data = []
	for r in rows:
		budget = flt(r.budget)
		actual = flt(r.actual)
		variance = budget - actual
		percent_used = (actual / budget * 100.0) if budget else 0
		data.append({"project": r.project, "budget": budget, "actual": actual,
					  "variance": variance, "percent_used": percent_used})
	return columns, data
