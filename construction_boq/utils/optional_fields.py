"""Custom fields on doctypes of optional apps (HRMS).

They cannot live in fixtures/custom_field.json: when one doctype in a fixture file is missing, the thinkNXG framework skips the whole file,
so a site without thinkNXG HR would lose every other custom field too. They are created here, only for doctypes that exist."""
import json
import os


def entries_for(existing_doctypes, entries):
	"""Pure: the entries whose doctype exists."""
	return [e for e in entries if e["dt"] in existing_doctypes]


def setup():
	import frappe

	path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "hrms_custom_fields.json")
	with open(path) as f:
		entries = json.load(f)
	present = {e["dt"] for e in entries if frappe.db.exists("DocType", e["dt"])}
	for e in entries_for(present, entries):
		if not frappe.db.exists("Custom Field", {"dt": e["dt"], "fieldname": e["fieldname"]}):
			doc = {k: v for k, v in e.items() if k not in ("name", "creation", "modified", "owner", "modified_by", "docstatus", "idx")}
			doc["doctype"] = "Custom Field"
			frappe.get_doc(doc).insert(ignore_permissions=True)
