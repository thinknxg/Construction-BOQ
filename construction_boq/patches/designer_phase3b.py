"""Phase 3b: Product Design colour becomes a Link to Colour, new sub panel / shape / handle fields.
Existing free-text colours become Colour records (no surcharge) so no design loses its colour. Idempotent."""
import frappe


def execute():
	for dt in ("product_design_subpanel", "product_design_cell", "product_design", "profile_system_cutting_rule", "opening_type"):
		frappe.reload_doc("Construction BOQ", "doctype", dt)
	for (name,) in frappe.db.sql("select distinct colour from `tabProduct Design` where ifnull(colour, '') != ''"):
		if not frappe.db.exists("Colour", name):
			frappe.get_doc({"doctype": "Colour", "colour_name": name}).insert(ignore_permissions=True)
