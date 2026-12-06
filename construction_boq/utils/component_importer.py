"""Import (CSV or Excel) of component Items, Hardware Sets and Cutting Rule Templates, and of Item Prices.

Same rules as the catalogue import: validate everything first (dry_run=1), real run is all-or-nothing,
existing records follow the duplicate policy (update / skip / error).
"""
import frappe
from frappe import _

from construction_boq.utils import catalogue_core as core
from construction_boq.utils import component_import as ci
from construction_boq.utils import price_import as pi
from construction_boq.utils.catalogue_importer import _read

KINDS = {"Component Item": "Item", "Hardware Set": "Hardware Set", "Cutting Rules": "Cutting Rule Template"}
TEMPLATES = {k: ci.SPECS[k]["required"] + ci.SPECS[k]["optional"] for k in ci.SPECS}


@frappe.whitelist()
def template(kind="Component Item"):
	if kind not in TEMPLATES:
		frappe.throw(_("Unknown import {0}").format(kind))
	return ",".join(TEMPLATES[kind]) + "\n"


@frappe.whitelist()
def price_template():
	return ",".join(pi.REQUIRED + pi.OPTIONAL) + "\n"


def _failed(e):
	frappe.db.rollback()
	return {"ok": False, "errors": [{"line": 0, "message": str(e)}], "created": 0, "updated": 0, "skipped": 0}


def _result(clean, errs):
	n = lambda a: sum(r["_action"] == a for r in clean)
	return {"ok": not errs, "errors": sorted(errs, key=lambda e: e["line"]), "created": n("create"), "updated": n("update"), "skipped": n("skip")}


def _check_policy(on_duplicate):
	if on_duplicate not in core.POLICIES:
		frappe.throw(_("Duplicate handling must be one of: {0}").format(", ".join(core.POLICIES)))


def _prepare(kind, text, on_duplicate):
	rows, errors = ci.parse(kind, text)
	if errors:
		return [], [{"line": 1, "message": e} for e in errors]
	if kind == "Component Item":
		return ci.validate_items(rows, set(frappe.get_all("Item Group", pluck="name")), set(frappe.get_all("UOM", pluck="name")),
			set(frappe.get_all("Item", filters={"item_code": ["in", [r["item_code"] for r in rows if r.get("item_code")] or [""]]}, pluck="name")), on_duplicate)
	if kind == "Hardware Set":
		systems = {s: set(frappe.get_all("Profile System Parameter", filters={"parent": s}, pluck="param_name")) for s in frappe.get_all("Profile System", pluck="name")}
		items = set(frappe.get_all("Item", filters={"item_code": ["in", [r["item_code"] for r in rows if r.get("item_code")] or [""]]}, pluck="name"))
		covered = {(h.profile_system, h.opening_type): h.name for h in frappe.get_all("Hardware Set", filters={"disabled": 0}, fields=["name", "profile_system", "opening_type"])}
		return ci.validate_hardware_sets(rows, systems, set(frappe.get_all("Opening Type", pluck="name")), items,
			set(frappe.get_all("Hardware Set", pluck="name")), covered, on_duplicate)
	return ci.validate_cutting_rules(rows, set(frappe.get_all("Profile", pluck="name")), set(frappe.get_all("Opening Type", pluck="name")),
		set(frappe.get_all("Material Type", pluck="name")), set(frappe.get_all("Cutting Rule Template", pluck="name")), on_duplicate)


def _save(kind, r):
	if kind == "Component Item":
		doc = frappe.get_doc("Item", r["item_code"]) if r["_action"] == "update" else frappe.new_doc("Item")
		doc.item_code = r["item_code"]
		doc.item_name = r["item_name"]
		doc.window_component_type = r["component_type"]
		for k in ("item_group", "stock_uom", "description"):
			if r.get(k):
				doc.set(k, r[k])
		if r["_action"] == "create":
			doc.is_stock_item = 1
	elif kind == "Hardware Set":
		doc = frappe.get_doc("Hardware Set", r["set_name"]) if r["_action"] == "update" else frappe.new_doc("Hardware Set")
		doc.set_name, doc.profile_system, doc.opening_type = r["set_name"], r["profile_system"], r["opening_type"]
		doc.set("items", r["items"])
	else:
		doc = frappe.get_doc("Cutting Rule Template", r["template_name"]) if r["_action"] == "update" else frappe.new_doc("Cutting Rule Template")
		doc.template_name = r["template_name"]
		if r.get("material_type"):
			doc.material_type = r["material_type"]
		doc.set("cutting_rules", r["rules"])
	doc.save() if r["_action"] == "update" else doc.insert()


@frappe.whitelist()
def import_components(file_url, kind="Component Item", dry_run=1, on_duplicate="update"):
	"""Create or update component Items, Hardware Sets or Cutting Rule Templates from a CSV / XLSX. dry_run=1 only checks."""
	if kind not in KINDS:
		frappe.throw(_("Unknown import {0}").format(kind))
	_check_policy(on_duplicate)
	frappe.has_permission(KINDS[kind], "create", throw=True)
	clean, errs = _prepare(kind, _read(file_url), on_duplicate)
	result = _result(clean, errs)
	if errs or int(dry_run):
		return result
	try:
		for r in clean:
			if r["_action"] != "skip":
				_save(kind, r)
	except Exception as e:
		return _failed(e)
	return result


@frappe.whitelist()
def import_prices(file_url, price_list, dry_run=1, on_duplicate="update"):
	"""Create or update Item Price records in one Price List from a CSV / XLSX of item codes and rates."""
	_check_policy(on_duplicate)
	frappe.has_permission("Item Price", "create", throw=True)
	if not frappe.db.exists("Price List", price_list):
		frappe.throw(_("Price List {0} does not exist").format(price_list))
	pl = frappe.db.get_value("Price List", price_list, ["buying", "selling", "currency"], as_dict=True)
	rows, errors = pi.parse(_read(file_url))
	if errors:
		return _result([], [{"line": 1, "message": e} for e in errors])
	codes = [r["item_code"] for r in rows if r.get("item_code")] or [""]
	items = {i.name: i.stock_uom for i in frappe.get_all("Item", filters={"name": ["in", codes]}, fields=["name", "stock_uom"])}
	existing = {(p.item_code, p.uom or items.get(p.item_code), str(p.valid_from or "")): p.name for p in frappe.get_all(
		"Item Price", filters={"price_list": price_list, "item_code": ["in", codes]}, fields=["name", "item_code", "uom", "valid_from"])}
	clean, errs = pi.validate(rows, items, set(frappe.get_all("UOM", pluck="name")), set(frappe.get_all("Supplier", pluck="name")), existing, on_duplicate)
	result = _result(clean, errs)
	if errs or int(dry_run):
		return result
	try:
		for r in clean:
			if r["_action"] == "skip":
				continue
			doc = frappe.get_doc("Item Price", r["_name"]) if r["_action"] == "update" else frappe.new_doc("Item Price")
			if r["_action"] == "create":
				doc.update({"price_list": price_list, "item_code": r["item_code"], "uom": r["uom"], "valid_from": r["valid_from"]})
			doc.price_list_rate = r["rate"]
			doc.valid_upto = r["valid_upto"]
			if r["supplier"] and pl.buying:
				doc.supplier = r["supplier"]
			if r["min_qty"] is not None:
				doc.min_qty = r["min_qty"]
			doc.save() if r["_action"] == "update" else doc.insert()
	except Exception as e:
		return _failed(e)
	return result
