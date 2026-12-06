"""Procurement: Material Request for the shortage of an Estimate or Sales Order (standard thinkNXG ERP documents)."""
import frappe
from frappe import _
from frappe.utils import add_days, cint, flt, nowdate

from construction_boq.utils import bom_builder, engineering, requirements


def _design_qty_pairs(source, name):
	"""[(product_design, units)] for an Estimate (Work qty) or a Sales Order (item qty)."""
	if source == "Estimate":
		est = frappe.get_doc("Estimate", name)
		return [(w.product_design, cint(round(flt(w.qty)))) for w in est.works if w.get("product_design") and flt(w.qty) > 0]
	so = frappe.get_doc("Sales Order", name)
	return [(i.get("product_design"), cint(round(flt(i.qty)))) for i in so.items if i.get("product_design") and flt(i.qty) > 0]


def _engineering(pairs):
	cache, cut, glass, hw, gaskets, parts = {}, [], [], [], [], []
	for d, n in pairs:
		e = cache.get(d) or cache.setdefault(d, engineering.design_engineering(d))
		cut += engineering.ec.scale(e["cutting"], n)
		glass += [dict(r, qty=r["qty"] * n, area_m2=round(r["area_m2"] * n, 4)) for r in e["glass"]]
		hw += engineering.ec.scale(e["hardware"], n)
		gaskets += engineering.ec.scale_gaskets(e["gaskets"], n)
		parts.append(engineering.glazing.scale(e["glazing"], n))
	return engineering.with_consumption({"cutting": cut, "glass": glass, "hardware": hw, "gaskets": engineering.ec.merge_gaskets(gaskets),
		"glazing": engineering.glazing.merge(engineering.glazing.concat(parts)), "skipped": []})


def _plan_bars(source, name):
	"""Stock bars per profile from the latest non-cancelled Cutting Plan of an Estimate, if any."""
	if source != "Estimate":
		return {}
	plan = frappe.get_all("Cutting Plan", filters={"estimate": name, "status": ["!=", "Cancelled"]}, pluck="name", order_by="creation desc", limit=1)
	if not plan:
		return {}
	bars = {}
	for b in frappe.get_all("Cutting Plan Bar", filters={"parent": plan[0], "source": "Stock"}, fields=["profile"]):
		bars[b.profile] = bars.get(b.profile, 0) + 1
	return bars


def materials_for_engineering(eng):
	"""BOM rows (stock UOM) for an engineering result that already has consumption; raises with every data problem listed."""
	codes = {c["profile"] for c in eng["consumption"]}
	profiles = {p.name: {"item": p.item, "stock_uom": None} for p in frappe.get_all("Profile", filters={"name": ["in", list(codes) or [""]]}, fields=["name", "item"])}
	names = bom_builder.glass_type_names(eng)
	gts = {g.name: {"item": g.item, "stock_uom": None, "wastage_percent": g.wastage_percent}
		for g in frappe.get_all("Glass Type", filters={"name": ["in", list(names) or [""]]}, fields=["name", "item", "wastage_percent"])}
	extra = bom_builder.extra_items(eng)
	items = [v["item"] for v in list(profiles.values()) + list(gts.values())] + [h["item_code"] for h in eng["hardware"]] + extra
	uoms = {r.name: r.stock_uom for r in frappe.get_all("Item", filters={"name": ["in", [i for i in items if i] or [""]]}, fields=["name", "stock_uom"])}
	for v in list(profiles.values()) + list(gts.values()):
		v["stock_uom"] = uoms.get(v["item"])
	rows, problems = bom_builder.build_items(eng, profiles, gts, uoms, frappe.db.get_single_value("BOQ Settings", "bar_costing") or "Whole bars")
	if problems:
		frappe.throw(_("Cannot calculate requirements:<br>{0}").format("<br>".join(problems)), title=_("Engineering data incomplete"))
	return rows


def required_materials(source, name):
	pairs = _design_qty_pairs(source, name)
	if not pairs:
		frappe.throw(_("{0} {1} has no lines linked to a Product Design").format(source, name))
	eng = _engineering(pairs)
	bars = _plan_bars(source, name)
	for c in eng["consumption"]:  # an optimised plan replaces the indicative bar count
		if c["profile"] in bars:
			c["bars"] = bars[c["profile"]]
			c["required_m"] = round(bars[c["profile"]] * flt(c["stock_length_m"]), 3)
	rows = materials_for_engineering(eng)
	return rows, bool(bars)


def available_qty(item_codes):
	"""Actual stock plus quantity already on Purchase Orders. Reservations for other orders are not deducted."""
	out = {}
	for b in frappe.get_all("Bin", filters={"item_code": ["in", list(item_codes) or [""]]}, fields=["item_code", "actual_qty", "ordered_qty"]):
		out[b.item_code] = out.get(b.item_code, 0) + flt(b.actual_qty) + flt(b.ordered_qty)
	return out


@frappe.whitelist()
def shortage_report(source, name, net_of_stock=1):
	if source not in ("Estimate", "Sales Order"):
		frappe.throw(_("Source must be an Estimate or a Sales Order"))
	frappe.has_permission(source, "read", name, throw=True)
	rows, used_plan = required_materials(source, name)
	return {"used_cutting_plan": used_plan, "rows": requirements.shortages(rows, available_qty([r["item_code"] for r in rows]), cint(net_of_stock))}


@frappe.whitelist()
def make_material_request(source, name, net_of_stock=1, required_by=None):
	"""Purchase Material Request (draft) for what must still be bought."""
	frappe.has_permission("Material Request", "create", throw=True)
	res = shortage_report(source, name, net_of_stock)
	if not res["rows"]:
		frappe.throw(_("Nothing to order: stock covers the requirement"))
	company = frappe.db.get_value("Sales Order", name, "company") if source == "Sales Order" else \
		frappe.defaults.get_user_default("Company") or frappe.db.get_single_value("Global Defaults", "default_company")
	mr = frappe.get_doc({
		"doctype": "Material Request", "material_request_type": "Purchase", "company": company,
		"schedule_date": required_by or add_days(nowdate(), 7),
		"items": [{"item_code": r["item_code"], "qty": r["to_order"], "uom": r["uom"], "schedule_date": required_by or add_days(nowdate(), 7)} for r in res["rows"]],
	})
	mr.insert()
	return mr.name
