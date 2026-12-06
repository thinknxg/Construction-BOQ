"""Profile.colour became a link to Colour: create a Colour record for every free-text value already used (idempotent; no surcharge)."""
import frappe


def execute():
	frappe.reload_doc("Construction BOQ", "doctype", "colour")
	frappe.reload_doc("Construction BOQ", "doctype", "profile")
	for v in frappe.get_all("Profile", filters={"colour": ["is", "set"]}, pluck="colour", distinct=True):
		v = (v or "").strip()
		if v and not frappe.db.exists("Colour", v):
			frappe.get_doc({"doctype": "Colour", "colour_name": v}).insert(ignore_permissions=True)
