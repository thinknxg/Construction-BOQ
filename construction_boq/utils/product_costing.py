"""Product Costing: prices a Product Design's bill of materials from a Price List and the fabrication route."""
import frappe
from frappe import _
from frappe.utils import cint, flt, now_datetime, nowdate

from construction_boq.utils import bom_builder, costing, production, procurement
from construction_boq.utils import product_design as pd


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


def _pricing_rules():
	return frappe.get_all("Window Pricing Rule", filters={"disabled": 0}, fields=["name", "price_tier", "material_type", "product_category", "disabled"])


RULE_FIELDS = ("price_list", "wastage_percent", "overhead_percent", "margin_percent", "discount_percent", "tax_percent",
	"installation_rate_per_sqm", "installation_fixed")


def apply_pricing_rule(doc, design=None):
	"""Copy a Window Pricing Rule into the sheet. With only a tier set, pick the most specific rule for the design."""
	if not doc.pricing_rule and doc.price_tier:
		design = design or frappe.get_doc("Product Design", doc.product_design)
		r = costing.pick_pricing_rule(_pricing_rules(), doc.price_tier, design.material_type, design.product_category)
		if not r:
			frappe.throw(_("No {0} Window Pricing Rule for {1} / {2}").format(doc.price_tier, design.material_type or "-", design.product_category or "-"))
		doc.pricing_rule = r["name"]
	if not doc.pricing_rule:
		return
	rule = frappe.get_doc("Window Pricing Rule", doc.pricing_rule)
	if rule.disabled:
		frappe.throw(_("Pricing Rule {0} is disabled").format(rule.name))
	doc.price_tier = rule.price_tier
	for f in RULE_FIELDS:
		doc.set(f, rule.get(f))


def _fabrication_rules():
	return frappe.get_all("Fabrication Rule", filters={"disabled": 0}, fields=["rule_name", "basis", "rate", "material_type", "product_category", "opening_type", "disabled"])


def calculate(doc):
	design = frappe.get_doc("Product Design", doc.product_design)
	if not doc.price_list:
		frappe.throw(_("Choose a Price List or a Pricing Rule"))
	rows = materials_for_design(design.name)
	prices, missing = costing.price_rows(rows, _list_prices(doc.price_list, rows), _profile_fallback(rows))
	if missing:
		frappe.throw(_("No rate in Price List {0} (or Profile cost) for: {1}").format(doc.price_list, ", ".join(missing)), title=_("Prices missing"))
	if not doc.colour and design.get("colour"):
		doc.colour = design.colour                      # the design's own colour / finish is the default for its cost sheet
	if not doc.get("surface_treatment") and design.get("surface_treatment"):
		doc.surface_treatment = design.surface_treatment
	recs = [frappe.db.get_value("Colour", doc.colour, ["surcharge_type", "surcharge_percent", "surcharge_amount"], as_dict=True) if doc.colour else None,
		frappe.db.get_value("Surface Treatment", doc.surface_treatment, ["surcharge_type", "surcharge_percent", "surcharge_amount"], as_dict=True) if doc.get("surface_treatment") else None]
	surcharge, surcharge_amount = costing.surcharges(recs)    # percent of profile cost + fixed amount per unit, colour and treatment together
	ops = _route_operations(design)
	if not ops:
		frappe.msgprint(_("No Fabrication Route for {0}: labour is 0.").format(design.material_type), indicator="orange", alert=True)
	metrics = costing.design_metrics(flt(design.width), flt(design.height), pd.panel_openings(design))
	metrics["area_m2"] = costing.rnd(pd.area_cm2(design) / 10000.0, 4)       # shaped frames: the real outline, not the bounding box
	try:
		fab, fab_lines = costing.fabrication_cost(_fabrication_rules(), design.material_type, design.product_category, metrics)
		s = costing.breakdown(prices, costing.labour_cost(ops), fab, flt(doc.installation_rate_per_sqm), flt(doc.installation_fixed), metrics["area_m2"],
			surcharge, flt(doc.wastage_percent), flt(doc.overhead_percent), flt(doc.margin_percent), flt(doc.discount_percent), flt(doc.tax_percent), max(cint(doc.qty), 1), surcharge_amount)
	except costing.CostingError as e:
		frappe.throw(str(e))
	doc.set("rows", [])
	for r in prices:
		doc.append("rows", {"item_code": r["item_code"], "source": r["source"], "qty": r["qty"], "uom": r["uom"], "rate": r["rate"], "rate_source": r["rate_source"], "amount": r["amount"]})
	doc.colour_surcharge = s["coating"]
	for k in ("material", "wastage", "labour", "fabrication", "installation", "overhead", "unit_cost", "margin", "price_before_discount", "discount",
			"net_price", "tax", "unit_price", "total_cost", "total_price", "total_net", "total_tax"):
		doc.set(k, s[k])
	doc.fabrication_detail = "\n".join("{rule}: {quantity:g} x {rate:g} ({basis}) = {amount:,.2f}".format(**l) for l in fab_lines)
	doc.design_revision, doc.calculated_on = design.revision, now_datetime()


def setup():
	"""after_migrate: classify Items so hardware, gaskets and accessories can be listed and filtered (idempotent)."""
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
	create_custom_fields({"Item": [{"fieldname": "window_component_type", "label": "Window / Door Component", "fieldtype": "Select",
		"options": "\nProfile\nGlass\nHardware\nGasket\nAccessory\nConsumable", "insert_after": "item_group", "in_standard_filter": 1}]}, update=True)
