"""Seed standard Opening Types (idempotent)."""
import frappe

OPENINGS = [
	("Fixed", "Fixed", 0), ("Sliding", "Slide", 1), ("Single Sliding", "Slide", 1), ("Double Sliding", "Slide", 1),
	("Three-Track Sliding", "Slide", 1), ("Four-Track Sliding", "Slide", 1),
	("Casement", "Hinged Side", 1), ("Side Hung", "Hinged Side", 1), ("French", "Hinged Side", 1),
	("Top Hung", "Hung Top", 1), ("Bottom Hung", "Hung Bottom", 1), ("Tilt and Turn", "Tilt Turn", 1),
	("Bi-fold", "Fold", 1), ("Folding", "Fold", 1), ("Lift and Slide", "Lift Slide", 1), ("Pivot", "Pivot", 1),
]


def execute():
	for dt in ("opening_type", "profile_system", "estimate_work", "product_design", "product_design_column", "product_design_cell"):
		frappe.reload_doc("Construction BOQ", "doctype", dt)
	for name, symbol, movable in OPENINGS:
		if not frappe.db.exists("Opening Type", name):
			frappe.get_doc({"doctype": "Opening Type", "opening_type": name, "symbol": symbol, "is_movable": movable}).insert(ignore_permissions=True)
