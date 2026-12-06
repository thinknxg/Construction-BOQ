"""Glass order sheet (pure): panes grouped by glass type and size, with wastage and processing.

For each glass type: net area = sum of the panes' areas; order area = net area x (1 + wastage %);
processing charge = net area x processing charge per m2 (cut glass is what gets processed).
Panes with no glass type are listed under "(no glass type)" with no wastage or charge.
"""
NO_TYPE = "(no glass type)"


def summarise(glass_rows, glass_types):
	"""glass_rows: [{"glass_type","width_mm","height_mm","qty","area_m2"}]
	glass_types: {name: {"thickness_mm","wastage_percent","processing_charge_per_sqm","supplier"}}
	Returns a flat list: one line per (type, width, height) followed by a total row for the type."""
	by_type = {}
	for r in glass_rows:
		t = r.get("glass_type") or NO_TYPE
		sizes = by_type.setdefault(t, {})
		key = (r["width_mm"], r["height_mm"])
		d = sizes.setdefault(key, {"qty": 0, "area_m2": 0.0})
		d["qty"] += r.get("qty") or 0
		d["area_m2"] += r.get("area_m2") or 0.0
	out = []
	for t in sorted(by_type, key=lambda x: (x == NO_TYPE, x)):
		info = glass_types.get(t) or {}
		net, panes = 0.0, 0
		for (w, h), d in sorted(by_type[t].items(), key=lambda kv: (-kv[0][0], -kv[0][1])):
			out.append({"glass_type": t, "thickness_mm": info.get("thickness_mm"), "width_mm": w, "height_mm": h,
				"qty": d["qty"], "area_m2": round(d["area_m2"], 4), "is_total": 0})
			net += d["area_m2"]
			panes += d["qty"]
		waste = float(info.get("wastage_percent") or 0)
		out.append({"glass_type": t, "thickness_mm": info.get("thickness_mm"), "width_mm": None, "height_mm": None, "qty": panes,
			"area_m2": round(net, 4), "wastage_percent": waste, "order_area_m2": round(net * (1 + waste / 100.0), 4),
			"processing_charge": round(net * float(info.get("processing_charge_per_sqm") or 0), 2), "supplier": info.get("supplier"), "is_total": 1})
	return out
