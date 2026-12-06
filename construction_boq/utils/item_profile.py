"""Keep Profile.item (the stock item a Profile is made from) filled in from the Items that use it."""
import frappe


def link_profile_item(doc, method=None):
	"""Item on_update: a Profile with no stock item yet takes this Item. An Item chosen by hand is never overwritten."""
	profile = doc.get("profile")
	if profile and not frappe.db.get_value("Profile", profile, "item"):
		frappe.db.set_value("Profile", profile, "item", doc.name, update_modified=False)
