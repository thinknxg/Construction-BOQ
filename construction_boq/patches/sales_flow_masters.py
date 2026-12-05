"""Phase 7: reload doctypes and create the sales-flow custom fields."""
import frappe

from construction_boq.utils import sales_flow


def execute():
	for dt in ("installation_check", "boq_settings"):
		frappe.reload_doc("Construction BOQ", "doctype", dt)
	sales_flow.setup()
