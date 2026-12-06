"""Engineering calculations (pure): cutting list, glass list, hardware list, profile consumption.

Input is a layout from product_geometry.build_layout (cm) plus rule dicts loaded from the Profile System.
All engineering lengths are millimetres. Nothing here knows about prices.

Formula variables
	every scope : W, H (overall mm), F (frame face mm), M (mullion face), T (transom face), IW, IH (inner area mm),
	              NC (columns), NP (panels), plus the Profile System parameters (by name)
	              RISE, ARCL, ARCO (arch rise, inner arc length, outer frame arc length in mm; 0 without an arch)
	              RISE, SLOPE, SLOPEO, SANG (gable / raked top: rise, inner and outer length of ONE sloping edge in mm, slope angle
	              in degrees: cut the sloping frame pieces at SANG-based mitres; a gable has two sloping edges)
	              ELLO, ELLI (round / oval window: outer and inner perimeter in mm)
	Mullion     : ML (length of this mullion mm; nested mullions are shorter than IH)
	Transom     : CW (length of this transom mm: column width, or the width of the nested panel it splits)
	Panel       : PW, PH (clear panel size mm), CW, CI (column no), RI (row no); the arch panel is "ARCH" (CI = RI = 0)
A rule may name a Frame Shape (Rectangle / Arch Top / Gable Top / Raked Top / Round); it then only applies to designs of that shape.
Rule scopes: Product (once), Mullion (per mullion), Transom (per transom), Panel (per panel, optional opening filter).
"""
import math

from construction_boq.utils import formula

BASE_VARS = ("W", "H", "F", "M", "T", "IW", "IH", "NC", "NP", "RISE", "ARCL", "ARCO", "SLOPE", "SLOPEO", "SANG", "ELLO", "ELLI")
SCOPE_VARS = {"Product": (), "Mullion": ("ML",), "Transom": ("CW",), "Panel": ("PW", "PH", "CW", "CI", "RI")}


class EngineeringError(ValueError):
	pass


def allowed_names(scope, params):
	return set(BASE_VARS) | set(SCOPE_VARS.get(scope, ())) | set(params or {})


def base_env(layout, params):
	env = {"W": layout["width"] * 10, "H": layout["height"] * 10, "F": layout["frame"] * 10,
		"M": layout.get("mullion_w", 0) * 10, "T": layout.get("transom_w", 0) * 10,
		"IW": layout["inner"]["w"] * 10, "IH": layout["inner"]["h"] * 10,
		"NC": len(layout["columns"]), "NP": len(layout["panels"]), "RISE": 0.0, "ARCL": 0.0, "ARCO": 0.0, "SLOPE": 0.0, "SLOPEO": 0.0, "SANG": 0.0, "ELLO": 0.0, "ELLI": 0.0}
	if layout.get("arch"):
		env.update({"RISE": layout["arch"]["rise"] * 10, "ARCL": layout["arch"]["arc"] * 10, "ARCO": layout["arch"]["arc_outer"] * 10})
	if layout.get("slope"):
		sl = layout["slope"]
		env.update({"RISE": sl["rise"] * 10, "SLOPE": sl["length"] * 10, "SLOPEO": sl["length_outer"] * 10, "SANG": sl["angle_deg"]})
	if layout.get("ellipse"):
		env.update({"ELLO": layout["ellipse"]["outer"] * 10, "ELLI": layout["ellipse"]["inner"] * 10})
	env.update({k: float(v) for k, v in (params or {}).items()})
	return env


def _ref(p):
	return p.get("ref") or "C{0}R{1}".format(p["column_no"], p["row_no"])


def _panel_env(env, p):
	e = dict(env)
	e.update({"PW": p["width"] * 10, "PH": p["height"] * 10, "CW": p["width"] * 10, "CI": p["column_no"], "RI": p["row_no"]})
	return e


def _eval(rule, expr_key, env, what):
	try:
		return formula.evaluate(rule.get(expr_key) or ("1" if expr_key == "qty_formula" else ""), env)
	except formula.FormulaError as e:
		raise EngineeringError("Rule '{0}' ({1}): {2}".format(rule.get("piece") or rule.get("profile"), what, e))


def _instances(rule, layout, env):
	scope = rule.get("scope") or "Product"
	if scope == "Product":
		yield env, "Product"
	elif scope == "Mullion":
		for i, m in enumerate(layout["mullions"], 1):
			e = dict(env)
			e["ML"] = m["h"] * 10
			yield e, "Mullion {0}".format(i)
	elif scope == "Transom":
		for i, t in enumerate(layout["transoms"], 1):
			e = dict(env)
			e["CW"] = t["w"] * 10
			yield e, "Transom {0}".format(i)
	elif scope == "Panel":
		for p in layout["panels"]:
			if rule.get("opening_type") and rule["opening_type"] != p.get("opening_type"):
				continue
			yield _panel_env(env, p), _ref(p)
	else:
		raise EngineeringError("Unknown rule scope {0}".format(scope))


def _round(v, n=1):
	return round(v + 0.0, n)


def cutting_list(layout, rules, params=None):
	"""One row per distinct (profile, piece, length, angles); qty summed over all instances."""
	env = base_env(layout, params)
	grouped = {}
	shape = layout.get("shape") or "Rectangle"
	for rule in rules:
		if rule.get("frame_shape") and rule["frame_shape"] != shape:
			continue
		for e, ref in _instances(rule, layout, env):
			qty = _eval(rule, "qty_formula", e, "qty")
			length = _eval(rule, "length_formula", e, "length")
			if qty < 0 or qty != int(qty):
				raise EngineeringError("Rule '{0}': quantity {1:g} must be a whole number >= 0".format(rule.get("piece"), qty))
			if qty == 0:
				continue
			if length <= 0:
				raise EngineeringError("Rule '{0}' gives a cutting length of {1:g} mm for {2}".format(rule.get("piece"), length, ref))
			key = (rule.get("profile"), rule.get("piece"), rule.get("component_type"), _round(length), rule.get("angle_1") or 0, rule.get("angle_2") or 0, rule.get("joint_type") or "")
			row = grouped.setdefault(key, {"profile": key[0], "piece": key[1], "component_type": key[2], "length_mm": key[3],
				"angle_1": key[4], "angle_2": key[5], "joint_type": key[6], "qty": 0, "refs": []})
			row["qty"] += int(qty)
			row["refs"].append(ref)
	out = list(grouped.values())
	for r in out:
		r["refs"] = ", ".join(r["refs"])
	return sorted(out, key=lambda r: (r["profile"] or "", r["piece"] or "", -r["length_mm"]))


def pick_glass_formula(overrides, opening_type, glass_type, width_formula, height_formula):
	"""overrides: [{"opening_type","glass_type","width_formula","height_formula"}] (blank = any).
	Most specific wins: opening + glass > opening only > glass only > the system's own formulas."""
	best, best_score = None, -1
	for o in overrides or []:
		ot, gt = o.get("opening_type") or None, o.get("glass_type") or None
		if ot and ot != opening_type or gt and gt != glass_type:
			continue
		score = (2 if ot else 0) + (1 if gt else 0)
		if score > best_score:
			best, best_score = o, score
	if best:
		return best["width_formula"], best["height_formula"]
	return width_formula, height_formula


def glass_list(layout, width_formula, height_formula, params=None, overrides=None):
	"""Glass size per panel from the Profile System's own formulas (optionally overridden per opening / glass type).
	Sizes in mm, area in m2."""
	env = base_env(layout, params)
	out = []
	for p in layout["panels"]:
		e = _panel_env(env, p)
		wf, hf = pick_glass_formula(overrides, p.get("opening_type"), p.get("glass_type"), width_formula, height_formula)
		try:
			gw, gh = formula.evaluate(wf or "PW", e), formula.evaluate(hf or "PH", e)
		except formula.FormulaError as ex:
			raise EngineeringError("Glass formula: {0}".format(ex))
		if gw <= 0 or gh <= 0:
			raise EngineeringError("Glass size for {0} is {1:g} x {2:g} mm; check the system's glass formulas".format(_ref(p), gw, gh))
		row = {"ref": _ref(p), "glass_type": p.get("glass_type"), "opening_type": p.get("opening_type"),
			"width_mm": _round(gw), "height_mm": _round(gh), "qty": 1, "area_m2": round(gw * gh / 1e6, 4)}
		if p.get("net_area_cm2"):
			# shaped glass is cut from a rectangle: ordering and costing use the bounding area, the shape's own area is shown for information
			ratio = p["net_area_cm2"] / (p["width"] * p["height"])
			row.update({"shape": p.get("shape"), "net_area_m2": round(gw * gh / 1e6 * ratio, 4)})
		out.append(row)
	return out


def hardware_list(layout, hardware_sets, params=None):
	"""hardware_sets: [{"name", "opening_type", "items": [{"item_code", "qty_formula"}]}] -> grouped item quantities.
	A panel uses the set named in its "hardware_set" when it has one, otherwise the set for its opening type.
	A panel's own handle_item / lock_item (one each) are added on top of the set."""
	env = base_env(layout, params)
	grouped = {}

	def add(code, qty, ref):
		g = grouped.setdefault(code, {"item_code": code, "qty": 0, "refs": []})
		g["qty"] += int(qty)
		g["refs"].append(ref)

	by_name = {hs.get("name"): hs for hs in hardware_sets if hs.get("name")}
	for p in layout["panels"]:
		e = _panel_env(env, p)
		ref = _ref(p)
		if p.get("hardware_set"):
			chosen = [by_name[p["hardware_set"]]] if p["hardware_set"] in by_name else []
			if not chosen:
				raise EngineeringError("Panel {0}: Hardware Set {1} does not belong to this Profile System or is disabled".format(ref, p["hardware_set"]))
		else:
			chosen = [hs for hs in hardware_sets if hs.get("opening_type") == p.get("opening_type")]
		for hs in chosen:
			for it in hs.get("items") or []:
				try:
					q = formula.evaluate(it.get("qty_formula") or "1", e)
				except formula.FormulaError as ex:
					raise EngineeringError("Hardware set item {0}: {1}".format(it.get("item_code"), ex))
				if q < 0 or q != int(q):
					raise EngineeringError("Hardware item {0}: quantity {1:g} must be a whole number >= 0".format(it.get("item_code"), q))
				add(it["item_code"], q, ref)
		for key, label in (("handle_item", "handle"), ("lock_item", "lock")):
			if p.get(key):
				pos = p.get("handle_position") if key == "handle_item" and p.get("handle_position") else ""
				add(p[key], 1, "{0} ({1}{2})".format(ref, label, ", " + pos.lower() if pos else ""))
	out = [dict(v, refs=", ".join(v["refs"])) for v in grouped.values() if v["qty"]]
	return sorted(out, key=lambda r: r["item_code"])


def consumption(cut_rows, profiles):
	"""Indicative profile consumption per profile code.
	profiles: {code: {"stock_length", "saw_kerf_mm", "cutting_allowance_mm", "waste_factor_percent"}}.
	Every piece consumes length + kerf + allowance; the waste factor is added on top; bars = ceil(required / stock length).
	(Bar-by-bar nesting is the cutting optimizer's job.)"""
	acc = {}
	for r in cut_rows:
		a = acc.setdefault(r["profile"], {"pieces": 0, "cut_mm": 0.0, "kerf_mm": 0.0})
		pr = profiles.get(r["profile"]) or {}
		a["pieces"] += r["qty"]
		a["cut_mm"] += r["qty"] * r["length_mm"]
		a["kerf_mm"] += r["qty"] * ((pr.get("saw_kerf_mm") or 0) + (pr.get("cutting_allowance_mm") or 0))
	out = []
	for code, a in sorted(acc.items(), key=lambda kv: kv[0] or ""):
		pr = profiles.get(code) or {}
		waste = pr.get("waste_factor_percent") or 0
		base = (a["cut_mm"] + a["kerf_mm"]) / 1000.0
		required = base * (1 + waste / 100.0)
		stock = pr.get("stock_length") or 0
		out.append({"profile": code, "pieces": a["pieces"], "cut_length_m": round(a["cut_mm"] / 1000.0, 3), "kerf_allowance_m": round(a["kerf_mm"] / 1000.0, 3),
			"waste_percent": waste, "required_m": round(required, 3), "stock_length_m": stock,
			"bars": int(math.ceil(required / stock - 1e-9)) if stock else None})
	return out


def scale(rows, factor, keys=("qty",)):
	"""Multiply quantities (e.g. by the number of units ordered)."""
	return [dict(r, **{k: r[k] * factor for k in keys if k in r}) for r in rows]
