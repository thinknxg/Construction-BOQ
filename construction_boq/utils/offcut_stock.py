"""Offcuts and scrap back to stock (pure): what a released cutting plan returns to inventory.

Only NEW stock bars and sheets are returned: an offcut that was already a remnant is not in the Stock Ledger, so its leftover is
not returned again (it stays a Profile / Glass Remnant). The posting assumes the full bar or sheet was issued to the job, so what was not
cut is put back: usable offcuts to the offcut warehouse, the rest as scrap to the scrap warehouse. Quantities are in the Item's own
stock UOM: metres for profiles, square metres for glass; any other UOM is reported as a problem, never guessed.
"""
from construction_boq.utils import bom_builder


def _merge(rows):
	acc = {}
	for r in rows:
		k = (r["item_code"], r["kind"])
		a = acc.setdefault(k, {"item_code": r["item_code"], "kind": r["kind"], "qty": 0.0, "uom": r["uom"], "source": r["source"]})
		a["qty"] = round(a["qty"] + r["qty"], 4)
	return sorted((a for a in acc.values() if a["qty"] > 0), key=lambda a: (a["kind"], a["item_code"]))


def profile_rows(bars, profiles):
	"""bars: [{"profile","source","offcut_mm","reusable"}]; profiles: {code: {"item","stock_uom"}} -> (rows, problems)."""
	rows, problems = [], []
	for b in bars:
		if b.get("source") != "Stock" or (b.get("offcut_mm") or 0) <= 0:
			continue
		p = profiles.get(b["profile"]) or {}
		if not p.get("item"):
			msg = "Profile {0} has no Stock Item".format(b["profile"])
			if msg not in problems:
				problems.append(msg)
			continue
		try:
			qty = bom_builder.metre_qty(p.get("stock_uom"), b["offcut_mm"] / 1000.0)
		except bom_builder.BomError as e:
			msg = "Profile {0}: {1}".format(b["profile"], e)
			if msg not in problems:
				problems.append(msg)
			continue
		rows.append({"item_code": p["item"], "kind": "offcut" if b.get("reusable") else "scrap", "qty": qty, "uom": p.get("stock_uom"), "source": "Profile " + b["profile"]})
	return _merge(rows), problems


def glass_rows(sheets, glass_types):
	"""sheets: [{"glass_type","source","width_mm","height_mm","used_area_m2","offcut_w","offcut_h","reusable"}] (offcut size = the new remnant, when reusable);
	glass_types: {name: {"item","stock_uom"}} -> (rows, problems)."""
	rows, problems = [], []
	for s in sheets:
		if s.get("source") != "Stock":
			continue
		g = glass_types.get(s["glass_type"]) or {}
		if not g.get("item"):
			msg = "Glass Type {0} has no Stock Item".format(s["glass_type"])
			if msg not in problems:
				problems.append(msg)
			continue
		total = s["width_mm"] * s["height_mm"] / 1e6
		keep = (s.get("offcut_w") or 0) * (s.get("offcut_h") or 0) / 1e6 if s.get("reusable") else 0.0
		scrap = max(total - (s.get("used_area_m2") or 0) - keep, 0.0)
		try:
			if keep:
				rows.append({"item_code": g["item"], "kind": "offcut", "qty": bom_builder.area_qty(g.get("stock_uom"), keep), "uom": g.get("stock_uom"), "source": "Glass " + s["glass_type"]})
			if scrap:
				rows.append({"item_code": g["item"], "kind": "scrap", "qty": bom_builder.area_qty(g.get("stock_uom"), scrap), "uom": g.get("stock_uom"), "source": "Glass " + s["glass_type"]})
		except bom_builder.BomError as e:
			msg = "Glass Type {0}: {1}".format(s["glass_type"], e)
			if msg not in problems:
				problems.append(msg)
	return _merge(rows), problems
