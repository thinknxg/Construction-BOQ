"""Turn engineering output into standard BOM rows (pure; no database).

thinkNXG ERP BOM rows are in the Item's stock UOM, so each material kind is converted explicitly and an unsupported
UOM is reported instead of guessed:
	profiles : metre UOM -> required length (m, incl. kerf/allowance/waste); count UOM (bar/nos) -> bars
	glass    : area UOM  -> glass area (m2) x (1 + wastage %); count UOM -> panel count
	hardware : count UOM -> quantity
"""
import math

METRE = {"meter", "metre", "meters", "metres", "m", "mtr"}
AREA = {"square meter", "square metre", "sq m", "sq.m", "sqm", "m2", "m²"}
COUNT = {"nos", "unit", "units", "piece", "pieces", "pcs", "bar", "bars", "number"}


class BomError(ValueError):
	pass


def _u(uom):
	return (uom or "").strip().lower()


BAR_MODES = ("Whole bars", "Length used")


def profile_qty(stock_uom, required_m, bars, stock_length_m=None, bar_mode="Whole bars"):
	"""Whole bars (default, conservative) or, with bar_mode "Length used", the fraction of a bar the required length takes."""
	u = _u(stock_uom)
	if u in METRE:
		return round(required_m, 3)
	if u in COUNT:
		if bar_mode == "Length used":
			if not stock_length_m:
				raise BomError("no stock length configured to cost by length used")
			return round(required_m / float(stock_length_m), 4)
		if not bars:
			raise BomError("no stock length configured to convert to bars")
		return float(bars)
	raise BomError("unsupported UOM '{0}' (use a metre or bar/Nos UOM)".format(stock_uom))


def glass_qty(stock_uom, area_m2, panels, wastage_percent=0):
	u = _u(stock_uom)
	if u in AREA:
		return round(area_m2 * (1 + (wastage_percent or 0) / 100.0), 4)
	if u in COUNT:
		return float(panels)
	raise BomError("unsupported UOM '{0}' (use a square-metre or Nos UOM)".format(stock_uom))


def metre_qty(stock_uom, length_m):
	if _u(stock_uom) in METRE:
		return round(length_m, 3)
	raise BomError("unsupported UOM '{0}' (use a metre UOM)".format(stock_uom))


def area_qty(stock_uom, area_m2):
	if _u(stock_uom) in AREA:
		return round(area_m2, 4)
	raise BomError("unsupported UOM '{0}' (use a square-metre UOM)".format(stock_uom))


def hardware_qty(stock_uom, qty):
	if _u(stock_uom) in COUNT:
		return float(qty)
	raise BomError("unsupported UOM '{0}' (use a Nos-type UOM)".format(stock_uom))


def glass_type_names(eng):
	"""Glass Types the BOM needs prices for: the panes when the build-up is known, else the panels' own types."""
	if eng.get("glazing") is not None:
		return {g["glass_type"] for g in eng["glazing"].get("panes", []) if g.get("glass_type")}
	return {g["glass_type"] for g in eng.get("glass") or [] if g.get("glass_type")}


def extra_items(eng):
	"""Item codes of spacers, interlayer film, edge service Items and gaskets."""
	gl = eng.get("glazing") or {}
	return [r["item"] for k in ("spacers", "interlayers", "edges") for r in gl.get(k, []) if r.get("item")] + [r["item_code"] for r in eng.get("gaskets") or []]


def build_items(eng, profiles, glass_types, hardware_uoms, bar_mode="Whole bars"):
	"""eng: {"consumption": [...], "glass": [...], "hardware": [...]} for ONE unit.
	profiles: {profile_code: {"item", "stock_uom"}}; glass_types: {name: {"item", "stock_uom", "wastage_percent"}};
	hardware_uoms: {item_code: stock_uom} (also used for spacer, film, edge and gasket Items).
	eng["glazing"] (glazing.build) replaces eng["glass"] when present; eng["gaskets"] are metres per Item.
	Returns (rows, problems); rows are merged per item."""
	rows, problems = {}, []

	def add(item, qty, uom, source):
		r = rows.setdefault(item, {"item_code": item, "qty": 0.0, "uom": uom, "source": source})
		r["qty"] = round(r["qty"] + qty, 4)

	for c in eng.get("consumption") or []:
		p = profiles.get(c["profile"]) or {}
		if not p.get("item"):
			problems.append("Profile {0} has no Stock Item".format(c["profile"]))
			continue
		try:
			add(p["item"], profile_qty(p.get("stock_uom"), c["required_m"], c.get("bars"), c.get("stock_length_m"), bar_mode), p.get("stock_uom"), "Profile " + c["profile"])
		except BomError as e:
			problems.append("Profile {0}: {1}".format(c["profile"], e))

	glazing = eng.get("glazing")
	by_glass = {}
	if glazing is not None:            # build-up aware: an IGU / laminated unit buys its panes, spacer and film, not the unit's own Item
		for g in glazing.get("panes") or []:
			a = by_glass.setdefault(g.get("glass_type"), {"area": 0.0, "panels": 0})
			a["area"] += g["area_m2"]
			a["panels"] += g.get("qty", 1)
	else:
		for g in eng.get("glass") or []:
			a = by_glass.setdefault(g.get("glass_type"), {"area": 0.0, "panels": 0})
			a["area"] += g["area_m2"] * g.get("qty", 1)
			a["panels"] += g.get("qty", 1)
	for name, a in by_glass.items():
		gt = glass_types.get(name) or {}
		if not name:
			problems.append("A panel has no Glass Type")
		elif not gt.get("item"):
			problems.append("Glass Type {0} has no Stock Item".format(name))
		else:
			try:
				add(gt["item"], glass_qty(gt.get("stock_uom"), a["area"], a["panels"], gt.get("wastage_percent")), gt.get("stock_uom"), "Glass " + name)
			except BomError as e:
				problems.append("Glass Type {0}: {1}".format(name, e))

	def by_length(label, item, qty_fn, amount):
		if not item:
			problems.append("{0} has no Item".format(label))
			return
		try:
			add(item, qty_fn(hardware_uoms.get(item), amount), hardware_uoms.get(item), label)
		except BomError as e:
			problems.append("{0} {1}: {2}".format(label, item, e))

	for g in (glazing or {}).get("spacers") or []:
		by_length("Spacer", g["item"], metre_qty, g["length_m"])
	for g in (glazing or {}).get("interlayers") or []:
		by_length("Interlayer", g["item"], area_qty, g["area_m2"])
	for g in (glazing or {}).get("edges") or []:
		if g.get("item"):                      # an edge process without a service Item is only costed in the glass order sheet
			by_length("Edge processing", g["item"], metre_qty, g["length_m"])
	for g in eng.get("gaskets") or []:
		by_length("Gasket", g["item_code"], metre_qty, g["length_m"])

	for h in eng.get("hardware") or []:
		uom = hardware_uoms.get(h["item_code"])
		try:
			add(h["item_code"], hardware_qty(uom, h["qty"]), uom, "Hardware")
		except BomError as e:
			problems.append("Hardware {0}: {1}".format(h["item_code"], e))

	return sorted(rows.values(), key=lambda r: r["item_code"]), problems
