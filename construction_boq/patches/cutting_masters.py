"""Phase 6: reload cutting-plan doctypes (no data to seed)."""
import frappe


def execute():
	for dt in ("profile_remnant", "cutting_plan_bar", "cutting_plan"):
		frappe.reload_doc("Construction BOQ", "doctype", dt)
