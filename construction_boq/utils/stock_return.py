"""Draft Stock Entry for offcuts and scrap returned by a released cutting plan (DB glue around offcut_stock)."""
import frappe
from frappe import _
from frappe.utils import flt

from construction_boq.utils import offcut_stock


def enabled():
	return bool(frappe.db.get_single_value("BOQ Settings", "return_offcuts_to_stock"))


def _stock_uoms(items):
	return {r.name: r.stock_uom for r in frappe.get_all("Item", filters={"name": ["in", [i for i in items if i] or [""]]}, fields=["name", "stock_uom"])}


def profile_rows(doc):
	codes = {b.profile for b in doc.bars}
	profiles = {p.name: {"item": p.item, "stock_uom": None} for p in frappe.get_all("Profile", filters={"name": ["in", list(codes) or [""]]}, fields=["name", "item"])}
	uoms = _stock_uoms([p["item"] for p in profiles.values()])
	for p in profiles.values():
		p["stock_uom"] = uoms.get(p["item"])
	return offcut_stock.profile_rows([{"profile": b.profile, "source": b.source, "offcut_mm": flt(b.offcut_mm), "reusable": b.reusable} for b in doc.bars], profiles)


def glass_rows(doc):
	names = {s.glass_type for s in doc.sheets}
	types = {g.name: {"item": g.item, "stock_uom": None} for g in frappe.get_all("Glass Type", filters={"name": ["in", list(names) or [""]]}, fields=["name", "item"])}
	uoms = _stock_uoms([t["item"] for t in types.values()])
	for t in types.values():
		t["stock_uom"] = uoms.get(t["item"])
	return offcut_stock.glass_rows([{"glass_type": s.glass_type, "source": s.source, "width_mm": flt(s.sheet_width_mm), "height_mm": flt(s.sheet_height_mm),
		"used_area_m2": flt(s.used_area_m2), "offcut_w": flt(s.offcut_w), "offcut_h": flt(s.offcut_h), "reusable": s.reusable} for s in doc.sheets], types)


def post(doc, rows, problems):
	"""Create the draft Material Receipt for `rows`; set doc.stock_entry. Returns the name or None. Problems are shown, never fatal."""
	if problems:
		frappe.msgprint("<br>".join(problems), title=_("Not returned to stock"), indicator="orange")
	settings = frappe.get_cached_doc("BOQ Settings")
	lines, skipped = [], 0
	for r in rows:
		wh = settings.offcut_warehouse if r["kind"] == "offcut" else settings.scrap_warehouse
		if not wh:
			skipped += 1
			continue
		rate = 0.0 if r["kind"] == "scrap" else flt(frappe.db.get_value("Item", r["item_code"], "valuation_rate")) or flt(frappe.db.get_value("Item", r["item_code"], "last_purchase_rate"))
		lines.append({"item_code": r["item_code"], "qty": r["qty"], "uom": r["uom"], "stock_uom": r["uom"], "conversion_factor": 1, "t_warehouse": wh,
			"basic_rate": rate, "allow_zero_valuation_rate": 0 if rate else 1})
	if skipped:
		frappe.msgprint(_("{0} line(s) skipped: no warehouse is set for them in BOQ Settings.").format(skipped), indicator="orange", alert=True)
	if not lines:
		return None
	se = frappe.get_doc({"doctype": "Stock Entry", "stock_entry_type": "Material Receipt", "purpose": "Material Receipt", "company": doc.company,
		"remarks": _("Offcuts and scrap returned by {0} {1}").format(doc.doctype, doc.name), "items": lines})
	se.insert()
	doc.db_set("stock_entry", se.name)
	doc.stock_entry = se.name
	frappe.msgprint(_("Draft Stock Entry {0} created for the offcuts and scrap. Review and submit it.").format(se.name), alert=True)
	return se.name


def undo(doc):
	"""Called when a plan is cancelled: a draft entry is deleted, a submitted one blocks the cancellation."""
	name = doc.get("stock_entry")
	if not name or not frappe.db.exists("Stock Entry", name):
		return
	ds = frappe.db.get_value("Stock Entry", name, "docstatus")
	if ds == 1:
		frappe.throw(_("Stock Entry {0} is submitted. Cancel it first, then cancel the plan.").format(name))
	if ds == 0:
		frappe.delete_doc("Stock Entry", name)
	doc.db_set("stock_entry", None)
	doc.stock_entry = None
