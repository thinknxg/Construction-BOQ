"""Profile catalogue import (CSV). Validate everything first; a real run is all-or-nothing."""
import frappe
from frappe import _

from construction_boq.utils import catalogue_import as ci

TEMPLATE = ",".join(["profile_code", "material_type", "profile_system", "stock_length"] + ci.OPTIONAL)


@frappe.whitelist()
def template():
	return TEMPLATE + "\n"


def _read(file_url):
	f = frappe.get_doc("File", {"file_url": file_url})
	f.check_permission("read")
	content = f.get_content()
	return content.decode("utf-8-sig") if isinstance(content, bytes) else content


@frappe.whitelist()
def import_profiles(file_url, dry_run=1):
	"""Create or update Profiles from an uploaded CSV. dry_run=1 only validates."""
	frappe.has_permission("Profile", "create", throw=True)
	rows, errors = ci.parse(_read(file_url))
	if errors:
		return {"ok": False, "errors": [{"line": 1, "message": e} for e in errors], "created": 0, "updated": 0}
	mats = set(frappe.get_all("Material Type", pluck="name"))
	systems = {s.name: s.material_type for s in frappe.get_all("Profile System", fields=["name", "material_type"])}
	existing = set(frappe.get_all("Profile", filters={"name": ["in", [r.get("profile_code") for r in rows] or [""]]}, pluck="name"))
	clean, errs = ci.validate(rows, mats, systems, existing)
	items = {r["item"] for r in clean if r.get("item")}
	found = set(frappe.get_all("Item", filters={"name": ["in", list(items) or [""]]}, pluck="name"))
	line = {r["profile_code"]: r["_line"] for r in rows}
	keep = []
	for r in clean:
		if r.get("item") and r["item"] not in found:
			errs.append({"line": line[r["profile_code"]], "message": _("Item {0} does not exist").format(r["item"])})
		else:
			keep.append(r)
	result = {"ok": not errs, "errors": sorted(errs, key=lambda e: e["line"]), "created": sum(r["_action"] == "create" for r in keep), "updated": sum(r["_action"] == "update" for r in keep)}
	if errs or int(dry_run):
		return result
	try:
		for r in keep:
			doc = frappe.get_doc("Profile", r["profile_code"]) if r["_action"] == "update" else frappe.new_doc("Profile")
			for k, v in r.items():
				if not k.startswith("_"):
					doc.set(k, v)
			doc.save() if r["_action"] == "update" else doc.insert()
	except Exception as e:
		frappe.db.rollback()
		return {"ok": False, "errors": [{"line": 0, "message": str(e)}], "created": 0, "updated": 0}
	return result
