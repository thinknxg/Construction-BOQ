"""Fill sensible defaults for the new Opening Type attributes on the standard types (idempotent; never overwrites)."""
import frappe

# direction is needed wherever a panel opens to one side; limits are left at 0 (= none) because they depend on the system
NEEDS_DIRECTION = ["Sliding", "Single Sliding", "Double Sliding", "Three-Track Sliding", "Four-Track Sliding",
	"Casement", "Side Hung", "French", "Bi-fold", "Folding", "Lift and Slide"]
DESCRIPTIONS = {"Fixed": "Fixed glazing, does not open", "Tilt and Turn": "Opens inward as a side hung or tilts from the top",
	"Top Hung": "Hinged at the top, opens outward", "Bottom Hung": "Hinged at the bottom, opens inward", "Pivot": "Turns on a central vertical or horizontal axis"}


def execute():
	frappe.reload_doc("Construction BOQ", "doctype", "opening_type")
	for name in NEEDS_DIRECTION:
		if frappe.db.exists("Opening Type", name) and not frappe.db.get_value("Opening Type", name, "requires_direction"):
			frappe.db.set_value("Opening Type", name, "requires_direction", 1, update_modified=False)
	for name, text in DESCRIPTIONS.items():
		if frappe.db.exists("Opening Type", name) and not frappe.db.get_value("Opening Type", name, "description"):
			frappe.db.set_value("Opening Type", name, "description", text, update_modified=False)
