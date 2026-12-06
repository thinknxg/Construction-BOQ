"""Catalogue import (CSV or Excel) for Profiles and Glass Types.

Everything is validated first; a real run is all-or-nothing. Existing codes follow the chosen duplicate policy
(update / skip / error); codes that only differ by spacing or punctuation are always rejected.
"""
import frappe
from frappe import _

from construction_boq.utils import catalogue_core as core
from construction_boq.utils import catalogue_import as ci
from construction_boq.utils import glass_import as gi

TEMPLATES = {
	"Profile": ["profile_code", "material_type", "profile_system", "stock_length"] + ci.OPTIONAL,
	"Glass Type": gi.REQUIRED + gi.OPTIONAL,
}
TEMPLATE = ",".join(TEMPLATES["Profile"])


@frappe.whitelist()
def template(kind="Profile"):
	if kind not in TEMPLATES:
		frappe.throw(_("Unknown catalogue {0}").format(kind))
	return ",".join(TEMPLATES[kind]) + "\n"


def _read(file_url):
	f = frappe.get_doc("File", {"file_url": file_url})
	f.check_permission("read")
	try:
		return core.to_csv_text(f.file_name or file_url, f.get_content())
	except ValueError as e:
		frappe.throw(str(e))


def _check_links(rows_clean, all_rows, field, doctype, errs):
	"""Rows whose `field` points at a missing record become errors; returns the rows that remain."""
	wanted = {r[field] for r in rows_clean if r.get(field)}
	found = set(frappe.get_all(doctype, filters={"name": ["in", list(wanted) or [""]]}, pluck="name"))
	line = {r.get("profile_code") or r.get("glass_type_name"): r["_line"] for r in all_rows}
	keep = []
	for r in rows_clean:
		if r.get(field) and r[field] not in found:
			errs.append({"line": line.get(r.get("profile_code") or r.get("glass_type_name"), 0), "message": _("{0} {1} does not exist").format(doctype, r[field])})
		else:
			keep.append(r)
	return keep


def _prepare(kind, text, on_duplicate):
	"""-> (rows, clean_rows, errors, key_field, doctype)"""
	if kind == "Profile":
		rows, errors = ci.parse(text)
		if errors:
			return rows, [], [{"line": 1, "message": e} for e in errors], "profile_code"
		mats = set(frappe.get_all("Material Type", pluck="name"))
		systems = {s.name: s.material_type for s in frappe.get_all("Profile System", fields=["name", "material_type"])}
		existing = set(frappe.get_all("Profile", pluck="name"))
		clean, errs = ci.validate(rows, mats, systems, existing, on_duplicate)
		clean = _check_links(clean, rows, "item", "Item", errs)
		clean = _check_links(clean, rows, "colour", "Colour", errs)
		clean = _check_links(clean, rows, "surface_treatment", "Surface Treatment", errs)
		return rows, clean, errs, "profile_code"
	rows, errors = gi.parse(text)
	if errors:
		return rows, [], [{"line": 1, "message": e} for e in errors], "glass_type_name"
	existing = set(frappe.get_all("Glass Type", pluck="name"))
	clean, errs = gi.validate(rows, existing, on_duplicate)
	clean = _check_links(clean, rows, "item", "Item", errs)
	clean = _check_links(clean, rows, "supplier", "Supplier", errs)
	return rows, clean, errs, "glass_type_name"


@frappe.whitelist()
def import_catalogue(file_url, kind="Profile", dry_run=1, on_duplicate="update"):
	"""Create or update Profiles / Glass Types from an uploaded CSV or XLSX. dry_run=1 only validates."""
	if kind not in TEMPLATES:
		frappe.throw(_("Unknown catalogue {0}").format(kind))
	if on_duplicate not in core.POLICIES:
		frappe.throw(_("Duplicate handling must be one of: {0}").format(", ".join(core.POLICIES)))
	frappe.has_permission(kind, "create", throw=True)
	rows, clean, errs, key = _prepare(kind, _read(file_url), on_duplicate)
	count = lambda a: sum(r["_action"] == a for r in clean)
	result = {"ok": not errs, "errors": sorted(errs, key=lambda e: e["line"]), "created": count("create"), "updated": count("update"), "skipped": count("skip")}
	if errs or int(dry_run):
		return result
	try:
		for r in clean:
			if r["_action"] == "skip":
				continue
			doc = frappe.get_doc(kind, r[key]) if r["_action"] == "update" else frappe.new_doc(kind)
			for k, v in r.items():
				if not k.startswith("_"):
					doc.set(k, v)
			doc.save() if r["_action"] == "update" else doc.insert()
	except Exception as e:
		frappe.db.rollback()
		return {"ok": False, "errors": [{"line": 0, "message": str(e)}], "created": 0, "updated": 0, "skipped": 0}
	return result


@frappe.whitelist()
def import_profiles(file_url, dry_run=1, on_duplicate="update"):
	"""Kept for existing callers: Profile catalogue import."""
	return import_catalogue(file_url, "Profile", dry_run, on_duplicate)
