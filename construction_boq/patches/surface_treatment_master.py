"""Profile.surface_treatment became a link to the new Surface Treatment master: create a record for every free-text value already used (idempotent; no surcharge)."""
import frappe


def execute():
	frappe.reload_doc("Construction BOQ", "doctype", "surface_treatment")
	for v in frappe.get_all("Profile", filters={"surface_treatment": ["is", "set"]}, pluck="surface_treatment", distinct=True):
		v = (v or "").strip()
		if v and not frappe.db.exists("Surface Treatment", v):
			frappe.get_doc({"doctype": "Surface Treatment", "treatment_name": v}).insert(ignore_permissions=True)
