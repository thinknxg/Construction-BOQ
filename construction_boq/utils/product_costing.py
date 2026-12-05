"""Product Costing: prices a Product Design's bill of materials from a Price List and the fabrication route."""
import frappe
from frappe import _
from frappe.utils import cint, flt, now_datetime, nowdate

from construction_boq.utils import bom_builder, costing, production, procurement


def materials_for_design(design):
	"""BOM rows (stock UOM) for ONE unit of an approved or draft design."""
	eng = procurement._engineering([(design, 1)])
	return procurement.materials_for_engineering(eng)


def _list_prices(price_list, rows):
	"""Latest valid Item Price per item whose UOM is blank or equals the BOM row UOM."""
	uom = {r["item_code"]: r["uom"] for r in rows}
	today = nowdate()
	out = {}
	for p in frappe.get_all("Item Price", filters={"price_list": price_list, "item_code": ["in", list(uom) or [""]]},
			fields=["item_code", "price_list_rate", "uom", "valid_from", "valid_upto"], order_by="valid_from desc"):
		if p.valid_from and str(p.valid_from) > today or p.valid_upto and str(p.valid_upto) < today:
			continue
		if (p.uom or uom[p.item_code]) != uom[p.item_code] or p.item_code in out:
			continue
		out[p.item_code] = flt(p.price_list_rate)
	return out


def _profile_fallback(rows):
	"""Profile.cost_per_metre, only usable when the BOM quantity is in metres."""
	uom = {r["item_code"]: r["uom"] for r in rows}
	out = {}
	for p in frappe.get_all("Profile", filters={"item": ["in", list(uom) or [""]]}, fields=["item", "cost_per_metre"]):
		if p.cost_per_metre and (uom.get(p.item) or "").strip().lower() in bom_builder.METRE:
			out[p.item] = flt(p.cost_per_metre)
	return out


def _route_operations(design_doc):
	route = production.pick_route(design_doc.material_type, design_doc.product_category)
	if not route:
		return []
	rates = {w.name: flt(w.hour_rate) for w in frappe.get_all("Workstation", filters={"name": ["in", [o.workstation for o in route.operations] or [""]]}, fields=["name", "hour_rate"])}
	return [{"time_in_mins": flt(o.time_in_mins), "hour_rate": rates.get(o.workstation, 0)} for o in route.operations]


def calculate(doc):
	design = frappe.get_doc("Product Design", doc.product_design)
	rows = materials_for_design(design.name)
	prices, missing = costing.price_rows(rows, _list_prices(doc.price_list, rows), _profile_fallback(rows))
	if missing:
		frappe.throw(_("No rate in Price List {0} (or Profile cost) for: {1}").format(doc.price_list, ", ".join(missing)), title=_("Prices missing"))
	surcharge = flt(frappe.db.get_value("Colour", doc.colour, "surcharge_percent")) if doc.colour else 0
	ops = _route_operations(design)
	if not ops:
		frappe.msgprint(_("No Fabrication Route for {0}: labour is 0.").format(design.material_type), indicator="orange", alert=True)
	s = costing.cost_sheet(prices, costing.labour_cost(ops), surcharge, flt(doc.overhead_percent), flt(doc.margin_percent), max(cint(doc.qty), 1))
	doc.set("rows", [])
	for r in prices:
		doc.append("rows", {"item_code": r["item_code"], "source": r["source"], "qty": r["qty"], "uom": r["uom"], "rate": r["rate"], "rate_source": r["rate_source"], "amount": r["amount"]})
	for k in ("material", "colour_surcharge", "labour", "overhead", "unit_cost", "margin", "unit_price", "total_cost", "total_price"):
		doc.set(k, s[k])
	doc.design_revision, doc.calculated_on = design.revision, now_datetime()


def setup():
	"""after_migrate: classify Items so hardware, gaskets and accessories can be listed and filtered (idempotent)."""
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
	create_custom_fields({"Item": [{"fieldname": "window_component_type", "label": "Window / Door Component", "fieldtype": "Select",
		"options": "\nProfile\nGlass\nHardware\nGasket\nAccessory\nConsumable", "insert_after": "item_group", "in_standard_filter": 1}]}, update=True)
