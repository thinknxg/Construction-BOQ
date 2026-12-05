"""Turn engineering output into standard BOM rows (pure; no database).

ERPNext BOM rows are in the Item's stock UOM, so each material kind is converted explicitly and an unsupported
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


def profile_qty(stock_uom, required_m, bars):
	u = _u(stock_uom)
	if u in METRE:
		return round(required_m, 3)
	if u in COUNT:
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


def hardware_qty(stock_uom, qty):
	if _u(stock_uom) in COUNT:
		return float(qty)
	raise BomError("unsupported UOM '{0}' (use a Nos-type UOM)".format(stock_uom))


def build_items(eng, profiles, glass_types, hardware_uoms):
	"""eng: {"consumption": [...], "glass": [...], "hardware": [...]} for ONE unit.
	profiles: {profile_code: {"item", "stock_uom"}}; glass_types: {name: {"item", "stock_uom", "wastage_percent"}};
	hardware_uoms: {item_code: stock_uom}. Returns (rows, problems); rows are merged per item."""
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
			add(p["item"], profile_qty(p.get("stock_uom"), c["required_m"], c.get("bars")), p.get("stock_uom"), "Profile " + c["profile"])
		except BomError as e:
			problems.append("Profile {0}: {1}".format(c["profile"], e))

	by_glass = {}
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

	for h in eng.get("hardware") or []:
		uom = hardware_uoms.get(h["item_code"])
		try:
			add(h["item_code"], hardware_qty(uom, h["qty"]), uom, "Hardware")
		except BomError as e:
			problems.append("Hardware {0}: {1}".format(h["item_code"], e))

	return sorted(rows.values(), key=lambda r: r["item_code"]), problems
