"""Combination units: several finished designs side by side (or stacked) joined by a coupler profile (pure; no database).

Horizontal: parts stand on a common sill (bottom aligned), a coupler of the given face width sits between neighbours and is
as long as the shorter neighbour is high. Vertical: parts are left aligned and stacked, couplers run along the shorter width.
All sizes in cm.
"""
DIRECTIONS = ("Horizontal", "Vertical")


class ComboError(ValueError):
	pass


def arrange(parts, direction, coupler_cm):
	"""parts: [{"design", "width", "height", "repeat"}] -> {"width","height","items":[...],"couplers":[...]}.
	A part with repeat n is placed n times. items carry the part index, copy number and top-left position."""
	if direction not in DIRECTIONS:
		raise ComboError("Choose Horizontal or Vertical")
	coupler = float(coupler_cm or 0)
	if coupler < 0:
		raise ComboError("The coupler width cannot be negative")
	flat = []
	for i, p in enumerate(parts, 1):
		w, h, n = float(p.get("width") or 0), float(p.get("height") or 0), int(p.get("repeat") or 1)
		if w <= 0 or h <= 0:
			raise ComboError("Part {0} ({1}) has no size".format(i, p.get("design")))
		if n < 1:
			raise ComboError("Part {0}: repeat must be at least 1".format(i))
		for c in range(1, n + 1):
			flat.append({"part": i, "copy": c, "design": p["design"], "width": w, "height": h})
	if len(flat) < 2:
		raise ComboError("A combination needs at least two units")
	horizontal = direction == "Horizontal"
	total_w = (sum(f["width"] for f in flat) + coupler * (len(flat) - 1)) if horizontal else max(f["width"] for f in flat)
	total_h = max(f["height"] for f in flat) if horizontal else (sum(f["height"] for f in flat) + coupler * (len(flat) - 1))
	items, couplers, pos = [], [], 0.0
	for j, f in enumerate(flat):
		x, y = (pos, total_h - f["height"]) if horizontal else (0.0, pos)
		items.append(dict(f, x=round(x, 2), y=round(y, 2)))
		pos += (f["width"] if horizontal else f["height"])
		if j < len(flat) - 1:
			nxt = flat[j + 1]
			if horizontal:
				length = min(f["height"], nxt["height"])
				couplers.append({"no": j + 1, "x": round(pos, 2), "y": round(total_h - length, 2), "w": coupler, "h": length, "length": length})
			else:
				length = min(f["width"], nxt["width"])
				couplers.append({"no": j + 1, "x": 0.0, "y": round(pos, 2), "w": length, "h": coupler, "length": length})
			pos += coupler
	return {"width": round(total_w, 2), "height": round(total_h, 2), "items": items, "couplers": couplers, "direction": direction, "coupler_w": coupler}


def merge_layouts(arrangement, layouts):
	"""layouts: {design: build_layout result}. One layout for drawing: every part's panels, mullions and transoms moved to its
	place, a frame rectangle per part (arched where the part is), coupler bars as mullions / transoms."""
	out = {"width": arrangement["width"], "height": arrangement["height"], "frame": 0, "inner": {"x": 0, "y": 0, "w": arrangement["width"], "h": arrangement["height"]},
		"mullions": [], "transoms": [], "columns": [], "panels": [], "frames": [], "shape": "Combination", "combination": True}
	for it in arrangement["items"]:
		lay = layouts[it["design"]]
		ox, oy = it["x"], it["y"]
		prefix = "U{0}".format(len(out["frames"]) + 1)
		out["frames"].append({"x": ox, "y": oy, "w": lay["width"], "h": lay["height"], "frame": lay["frame"], "arch": lay.get("arch"), "outline": lay.get("outline"), "label": prefix})
		for p in lay["panels"]:
			q = dict(p, x=round(p["x"] + ox, 2), y=round(p["y"] + oy, 2), ref="{0}:{1}".format(prefix, p["ref"]))
			if p.get("polygon"):
				q["polygon"] = [[round(a + ox, 2), round(b + oy, 2)] for a, b in p["polygon"]]
			out["panels"].append(q)
		for m in lay["mullions"]:
			out["mullions"].append({"x": round(m["x"] + ox, 2), "y": round(m["y"] + oy, 2), "w": m["w"], "h": m["h"]})
		for t in lay["transoms"]:
			out["transoms"].append({"x": round(t["x"] + ox, 2), "y": round(t["y"] + oy, 2), "w": t["w"], "h": t["h"]})
	for c in arrangement["couplers"]:
		bar = {"x": c["x"], "y": c["y"], "w": c["w"], "h": c["h"]}
		(out["mullions"] if arrangement["direction"] == "Horizontal" else out["transoms"]).append(bar)
	return out


def coupler_rows(arrangement, profile):
	"""Cutting rows for the couplers (one per joint), grouped by length."""
	if not profile or not arrangement["couplers"]:
		return []
	grouped = {}
	for c in arrangement["couplers"]:
		g = grouped.setdefault(round(c["length"] * 10, 1), {"profile": profile, "piece": "Coupler", "component_type": "Coupler", "length_mm": round(c["length"] * 10, 1),
			"angle_1": 0, "angle_2": 0, "joint_type": "Butt", "qty": 0, "refs": []})
		g["qty"] += 1
		g["refs"].append("Coupler {0}".format(c["no"]))
	return [dict(g, refs=", ".join(g["refs"])) for g in grouped.values()]
