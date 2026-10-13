import frappe


def execute(filters=None):
	filters = filters or {}
	conditions = []
	values = {}

	if filters.get("project"):
		conditions.append("project=%(project)s")
		values["project"] = filters["project"]
	if filters.get("company"):
		conditions.append("company=%(company)s")
		values["company"] = filters["company"]
	if filters.get("status"):
		conditions.append("status=%(status)s")
		values["status"] = filters["status"]

	where = ("where " + " and ".join(conditions)) if conditions else ""

	columns = [
		{"label": "BOQ", "fieldname": "name", "fieldtype": "Link", "options": "BOQ", "width": 150},
		{"label": "Project", "fieldname": "project", "fieldtype": "Link", "options": "Project", "width": 150},
		{"label": "Customer", "fieldname": "customer", "fieldtype": "Link", "options": "Customer", "width": 150},
		{"label": "Status", "fieldname": "status", "fieldtype": "Data", "width": 100},
		{"label": "Estimated Cost", "fieldname": "total_estimated_cost", "fieldtype": "Currency", "width": 130},
		{"label": "Selling Amount", "fieldname": "total_selling_amount", "fieldtype": "Currency", "width": 130},
		{"label": "Margin", "fieldname": "total_margin", "fieldtype": "Currency", "width": 120},
	]

	data = frappe.db.sql(
		f"""select name, project, customer, status, total_estimated_cost, total_selling_amount, total_margin
		from `tabBOQ` {where}
		order by boq_date desc""",
		values,
		as_dict=True,
	)
	return columns, data
