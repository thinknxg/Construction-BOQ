import frappe
from frappe import _

from construction_boq.utils.portal import get_customer_for_user

no_cache = 1


def get_context(context):
	if frappe.session.user == "Guest":
		frappe.throw(_("You need to be logged in to view this page"), frappe.PermissionError)

	context.title = _("My BOQs")

	is_system_manager = "System Manager" in frappe.get_roles(frappe.session.user)
	customer = get_customer_for_user(frappe.session.user)

	filters = {"docstatus": ["<", 2]}
	if not is_system_manager:
		if not customer:
			context.boqs = []
			return
		filters["customer"] = customer

	context.boqs = frappe.get_all(
		"BOQ",
		filters=filters,
		fields=[
			"name", "project", "customer", "site", "boq_date", "status",
			"total_estimated_cost", "total_selling_amount",
		],
		order_by="boq_date desc",
	)
