"""Safe data migration for the Works Profile enhancements.

* Existing Estimate Components are marked rate_manual=1 so project group rates can never overwrite
  historical pricing; item_group is back-filled from the Item.
* Total LM / Perimeter are back-filled on existing works (display only; totals are unaffected because
  existing prices do not use them).
* BOQ Settings get the default auto-quantity Item Groups when those groups exist.
Idempotent: safe to re-run.
"""
import frappe

from construction_boq.utils import estimate_calc as calc


def execute():
	frappe.reload_doc("Construction BOQ", "doctype", "estimate_component")
	frappe.reload_doc("Construction BOQ", "doctype", "estimate_work")

	item_groups = dict(frappe.get_all("Item", fields=["name", "item_group"], as_list=True))
	for c in frappe.db.sql("select name, item_code from `tabEstimate Component` where ifnull(item_group, '') = ''", as_dict=True):
		if item_groups.get(c.item_code):
			frappe.db.set_value("Estimate Component", c.name, "item_group", item_groups[c.item_code], update_modified=False)
	frappe.db.sql("update `tabEstimate Component` set rate_manual = 1 where ifnull(rate_manual, 0) = 0")

	for w in frappe.get_all("Estimate Work", fields=["name", "width", "height", "qty"]):
		frappe.db.set_value("Estimate Work", w.name, {
			"total_lm": calc.total_lm(w.width, w.height, w.qty),
			"perimeter": calc.perimeter(w.width, w.height),
		}, update_modified=False)

	if frappe.db.exists("DocType", "BOQ Settings"):
		frappe.reload_doc("Construction BOQ", "doctype", "boq_settings")
		s = frappe.get_doc("BOQ Settings")
		changed = False
		if not s.get("estimate_lm_item_group") and frappe.db.exists("Item Group", "Fasteners & Gaskets"):
			s.estimate_lm_item_group, changed = "Fasteners & Gaskets", True
		if not s.get("estimate_perimeter_item_group") and frappe.db.exists("Item Group", "Silicone"):
			s.estimate_perimeter_item_group, changed = "Silicone", True
		if not s.get("estimate_perimeter_divisor"):
			s.estimate_perimeter_divisor, changed = 4, True
		if changed:
			s.save(ignore_permissions=True)
