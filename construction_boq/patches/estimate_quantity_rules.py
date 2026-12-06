"""Move the two legacy auto-quantity settings (Fasteners & Gaskets -> Total LM, Silicone -> Perimeter / divisor)
into the configurable Estimate Quantity Rules table, and seed the Material Types / Product Categories.
Idempotent."""
import frappe

MATERIALS = ("Aluminium", "uPVC", "Wood")
CATEGORIES = ("Sliding Window", "Casement Window", "Fixed Window", "Tilt and Turn Window", "Door", "Sliding Door",
	"Curtain Wall", "Partition", "Louver", "Shutter", "Insect Screen")


def execute():
	for dt in ("estimate_quantity_rule", "boq_settings", "material_type", "product_category"):
		frappe.reload_doc("Construction BOQ", "doctype", dt)

	s = frappe.get_doc("BOQ Settings")
	if not s.get("estimate_quantity_rules"):
		meta = frappe.get_meta("BOQ Settings")     # the legacy settings no longer exist on a fresh install: use the shipped defaults
		old = lambda f, default: (frappe.db.get_single_value("BOQ Settings", f) if meta.has_field(f) else None) or default
		lm = old("estimate_lm_item_group", "Fasteners & Gaskets")
		per = old("estimate_perimeter_item_group", "Silicone")
		div = float(old("estimate_perimeter_divisor", 4))
		if frappe.db.exists("Item Group", lm):
			s.append("estimate_quantity_rules", {"item_group": lm, "basis": "Total LM", "divisor": 1, "multiplier": 1})
		if frappe.db.exists("Item Group", per):
			s.append("estimate_quantity_rules", {"item_group": per, "basis": "Perimeter", "divisor": div, "multiplier": 1})
		if s.get("estimate_quantity_rules"):
			s.save(ignore_permissions=True)

	for dt, field, values in (("Material Type", "material_type", MATERIALS), ("Product Category", "category_name", CATEGORIES)):
		for v in values:
			if not frappe.db.exists(dt, v):
				frappe.get_doc({"doctype": dt, field: v}).insert(ignore_permissions=True)
