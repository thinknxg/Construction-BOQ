"""Engineering calculations on saved documents (database glue around engineering_core)."""
import frappe
from frappe import _
from frappe.utils import cint, flt

from construction_boq.utils import engineering_core as ec
from construction_boq.utils import glazing
from construction_boq.utils import product_combo
from construction_boq.utils import product_design as pd


def _system_rules(profile_system):
	s = frappe.get_doc("Profile System", profile_system)
	params = {p.param_name: flt(p.value) for p in s.parameters}
	rules = [{"scope": r.scope, "frame_shape": r.get("frame_shape"), "opening_type": r.opening_type, "component_type": r.component_type, "piece": r.piece, "profile": r.profile,
		"qty_formula": r.qty_formula, "length_formula": r.length_formula, "angle_1": flt(r.angle_1), "angle_2": flt(r.angle_2), "joint_type": r.joint_type}
		for r in s.cutting_rules]
	return s, params, rules


def _glazing_rules(system):
	return [{"rule_type": r.rule_type, "frame_shape": r.get("frame_shape"), "opening_type": r.opening_type, "piece": r.piece, "profile": r.profile, "item": r.item,
		"sides": r.sides, "adjust_mm": flt(r.adjust_mm), "multiplier": flt(r.multiplier) or 1, "waste_percent": flt(r.waste_percent),
		"angle_1": flt(r.angle_1), "angle_2": flt(r.angle_2), "joint_type": r.joint_type} for r in system.glazing_rules]


def _glass_info(names):
	"""Build-up layers and edge process of the glass types in use, plus those of their component panes."""
	info, todo = {}, {n for n in names if n}
	while todo:
		for n in todo:
			doc = frappe.get_doc("Glass Type", n)
			info[n] = {"edge_process": doc.edge_process, "layers": [{"layer_type": l.layer_type, "glass_type": l.glass_type, "item": l.item,
				"inset_mm": flt(l.inset_mm)} for l in doc.layers]}
		todo = {l["glass_type"] for v in info.values() for l in v["layers"] if l["glass_type"]} - set(info)
	eps = {i["edge_process"] for i in info.values() if i["edge_process"]}
	edges = {e.name: {"edges": e.edges, "rate_per_m": flt(e.rate_per_m), "item": e.item}
		for e in frappe.get_all("Glass Edge Process", filters={"name": ["in", list(eps) or [""]]}, fields=["name", "edges", "rate_per_m", "item"])}
	return info, edges


def _hardware_sets(profile_system):
	out = []
	for name in frappe.get_all("Hardware Set", filters={"profile_system": profile_system, "disabled": 0}, pluck="name"):
		hs = frappe.get_doc("Hardware Set", name)
		out.append({"name": hs.name, "opening_type": hs.opening_type, "items": [{"item_code": i.item_code, "qty_formula": i.qty_formula} for i in hs.items]})
	return out


def _profiles(codes):
	rows = frappe.get_all("Profile", filters={"name": ["in", [c for c in codes if c] or [""]]},
		fields=["name", "stock_length", "saw_kerf_mm", "cutting_allowance_mm", "waste_factor_percent"])
	return {r.name: r for r in rows}


def design_engineering(design):
	"""Cutting list, glass list, hardware list and profile consumption for ONE unit of a Product Design."""
	doc = frappe.get_doc("Product Design", design) if isinstance(design, str) else design
	if pd.is_combo(doc):
		return combination_engineering(doc)
	layout = pd.compute_layout(doc)
	system, params, rules = _system_rules(doc.profile_system)
	try:
		glass = ec.glass_list(layout, system.glass_width_formula, system.glass_height_formula, params,
			[{"opening_type": g.opening_type, "glass_type": g.glass_type, "width_formula": g.width_formula, "height_formula": g.height_formula} for g in system.glass_formulas])
		by_ref = ec.glass_by_ref(glass)
		cut = ec.cutting_list(layout, rules, params, by_ref)
		beads, gaskets, skipped = ec.glazing_rules(layout, glass, _glazing_rules(system))
		cut = ec.merge_cutting(cut, beads)
		hardware = ec.hardware_list(layout, _hardware_sets(doc.profile_system), params, by_ref)
		types, edge_processes = _glass_info([g["glass_type"] for g in glass])
		build = glazing.build(glass, types, edge_processes)
	except (ec.EngineeringError, glazing.GlazingError) as e:
		frappe.throw(_("{0} ({1})").format(str(e), doc.name))
	return {"design": doc.name, "design_title": doc.design_title, "cutting": cut, "glass": glass, "hardware": hardware,
		"gaskets": gaskets, "glazing": build, "skipped": skipped}


def combination_engineering(doc):
	"""Every unit's engineering (times its repeat) plus the coupler pieces. Refs get the unit as a prefix, e.g. U2:C1R1."""
	arrangement, _layouts = pd.combo_arrangement(doc)
	cut, glass, hw, gaskets, parts, skipped = [], [], [], [], [], []
	cache = {}
	for it in arrangement["items"]:
		eng = cache.get(it["design"]) or cache.setdefault(it["design"], design_engineering(it["design"]))
		tag = "U{0}".format(arrangement["items"].index(it) + 1)
		cut += [dict(r, refs="{0}: {1}".format(tag, r["refs"])) for r in eng["cutting"]]
		glass += [dict(r, ref="{0}:{1}".format(tag, r["ref"])) for r in eng["glass"]]
		hw += [dict(r, refs="{0}: {1}".format(tag, r["refs"])) for r in eng["hardware"]]
		gaskets += [dict(r, refs="{0}: {1}".format(tag, r["refs"])) for r in eng["gaskets"]]
		parts.append(eng["glazing"])
		skipped += ["{0}:{1}".format(tag, x) for x in eng["skipped"]]
	cut += product_combo.coupler_rows(arrangement, doc.coupler_profile)
	if arrangement["couplers"] and not doc.coupler_profile and flt(doc.coupler_width_mm):
		frappe.throw(_("Choose the Coupler Profile of {0}").format(doc.name))
	return {"design": doc.name, "design_title": doc.design_title, "cutting": cut, "glass": glass, "hardware": hw,
		"gaskets": ec.merge_gaskets(gaskets), "glazing": glazing.merge(glazing.concat(parts)), "skipped": skipped}


def estimate_engineering(estimate):
	"""Aggregate engineering output of every Work linked to a Product Design, multiplied by the Work quantity."""
	est = frappe.get_doc("Estimate", estimate) if isinstance(estimate, str) else estimate
	cache, cut, glass, hw, gaskets, parts, skipped = {}, [], [], [], [], [], []
	for w in est.works:
		if not w.get("product_design"):
			continue
		qty = cint(round(flt(w.qty))) or 0
		if qty <= 0:
			continue
		eng = cache.get(w.product_design) or cache.setdefault(w.product_design, design_engineering(w.product_design))
		cut += [dict(r, qty=r["qty"] * qty, work_title=w.work_title, design=w.product_design) for r in eng["cutting"]]
		glass += [dict(r, qty=r["qty"] * qty, area_m2=round(r["area_m2"] * qty, 4), work_title=w.work_title, design=w.product_design) for r in eng["glass"]]
		hw += [dict(r, qty=r["qty"] * qty, work_title=w.work_title, design=w.product_design) for r in eng["hardware"]]
		gaskets += ec.scale_gaskets(eng["gaskets"], qty)
		parts.append(glazing.scale(eng["glazing"], qty))
		skipped += ["{0} {1}".format(w.work_title or w.idx, x) for x in eng["skipped"]]
	return {"estimate": est.name, "cutting": cut, "glass": glass, "hardware": hw,
		"gaskets": ec.merge_gaskets(gaskets), "glazing": glazing.merge(glazing.concat(parts)), "skipped": skipped}


def with_consumption(eng):
	profiles = {k: dict(v) for k, v in _profiles({r["profile"] for r in eng["cutting"]}).items()}
	eng["consumption"] = ec.consumption(eng["cutting"], profiles)
	eng["glazing_rows"] = glazing.flat_rows(eng["glazing"], eng["gaskets"])
	return eng


@frappe.whitelist()
def get_engineering(product_design=None, estimate=None):
	if bool(product_design) == bool(estimate):
		frappe.throw(_("Give either a Product Design or an Estimate"))
	if product_design:
		frappe.has_permission("Product Design", "read", product_design, throw=True)
		return with_consumption(design_engineering(product_design))
	frappe.has_permission("Estimate", "read", estimate, throw=True)
	return with_consumption(estimate_engineering(estimate))
