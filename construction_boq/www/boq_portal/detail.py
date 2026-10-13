import frappe
from frappe import _
from frappe.utils import flt

from construction_boq.utils.portal import user_can_view_boq

no_cache = 1


def get_context(context):
	if frappe.session.user == "Guest":
		frappe.throw(_("You need to be logged in to view this page"), frappe.PermissionError)

	name = frappe.form_dict.get("name")
	if not name or not frappe.db.exists("BOQ", name):
		frappe.throw(_("BOQ not found"), frappe.DoesNotExistError)

	boq = frappe.get_doc("BOQ", name)

	if not user_can_view_boq(boq.customer):
		frappe.throw(_("You are not permitted to view this BOQ"), frappe.PermissionError)

	context.title = boq.name
	context.boq = boq

	# Group items by work section, mirroring the "BOQ Standard" print format
	sections = []
	current = None
	for item in boq.boq_items:
		label = item.work_section or _("General")
		if not current or current["label"] != label:
			current = {"label": label, "lines": [], "subtotal": 0.0}
			sections.append(current)
		current["lines"].append(item)
		current["subtotal"] += flt(item.amount)
	context.sections = sections

	context.ra_bills = frappe.get_all(
		"RA Bill",
		filters={"boq": name, "docstatus": ["<", 2]},
		fields=["name", "bill_date", "total_amount", "net_payable", "docstatus", "sales_invoice"],
		order_by="bill_date desc",
	)

	context.tracker = frappe.get_all(
		"BOQ Procurement Tracker",
		filters={"boq": name},
		fields=[
			"item_code", "required_qty", "requested_qty", "ordered_qty",
			"received_qty", "consumed_qty", "balance_qty",
		],
	)

	progress_percent = 0.0
	total = 0.0
	count = 0
	for item in boq.boq_items:
		if flt(item.quantity):
			total += flt(item.measured_qty) / flt(item.quantity)
			count += 1
	if count:
		progress_percent = (total / count) * 100
	context.progress_percent = progress_percent
