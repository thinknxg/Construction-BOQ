"""Procurement requirement maths (pure)."""


def shortages(required, available, net_of_stock=True):
	"""required: [{"item_code","qty","uom"}]; available: {item_code: qty}.
	Returns rows [{"item_code","uom","required","available","to_order"}] with to_order > 0 only (all rows if not net_of_stock)."""
	out = []
	for r in required:
		have = float(available.get(r["item_code"], 0)) if net_of_stock else 0.0
		need = round(r["qty"] - have, 4)
		if need > 1e-9:
			out.append({"item_code": r["item_code"], "uom": r.get("uom"), "required": r["qty"], "available": have, "to_order": need})
	return out


def merge(*row_lists):
	"""Sum quantities of equal item_code (rows of {"item_code","qty","uom"}); first UOM wins, a UOM clash raises."""
	acc = {}
	for rows in row_lists:
		for r in rows:
			a = acc.setdefault(r["item_code"], {"item_code": r["item_code"], "qty": 0.0, "uom": r.get("uom")})
			if r.get("uom") != a["uom"]:
				raise ValueError("Item {0} appears in different UOMs ({1} / {2})".format(r["item_code"], a["uom"], r.get("uom")))
			a["qty"] = round(a["qty"] + r["qty"], 4)
	return sorted(acc.values(), key=lambda x: x["item_code"])
