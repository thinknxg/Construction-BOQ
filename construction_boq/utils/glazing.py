"""Glass build-up (pure): IGU / laminated layers, spacer bars, interlayer film and edge processing.

A Glass Type with a build-up lists its layers in order:
	Pane        a component Glass Type (e.g. 6 mm clear); one pane of the same size as the unit
	Spacer      an Item bought by length (metre); frame set back `inset_mm` from the glass edge
	Interlayer  an Item bought by area (PVB / SGP film); one sheet of the unit size
A plain Glass Type (no layers) is one pane of itself. Edge processing comes from the pane's own Glass Type, else from the unit's.

Sizes are millimetres, lengths in metres, areas in m2. Shaped glass (arch, gable, round) is calculated on its bounding
rectangle and its rows carry approx = 1 (curved edges and spacers are longer or shorter than the rectangle).
Nothing here knows about prices except the edge process rate, which is shown for information.
"""
LAYER_TYPES = ("Pane", "Spacer", "Interlayer")
EDGES = ("All Edges", "Width Edges", "Height Edges")


class GlazingError(ValueError):
	pass


def validate_layers(layers, own_name, lookup):
	"""layers: [{"layer_type","glass_type","item","thickness_mm","inset_mm"}]; lookup(name) -> {"has_layers": bool} or None.
	Raises GlazingError with the first problem; returns the total build-up thickness in mm."""
	if not layers:
		return 0.0
	panes, total = 0, 0.0
	for i, l in enumerate(layers, 1):
		t = l.get("layer_type")
		if t not in LAYER_TYPES:
			raise GlazingError("Layer {0}: choose Pane, Spacer or Interlayer".format(i))
		if (l.get("thickness_mm") or 0) < 0 or (l.get("inset_mm") or 0) < 0:
			raise GlazingError("Layer {0}: thickness and inset cannot be negative".format(i))
		total += l.get("thickness_mm") or 0
		if t == "Pane":
			panes += 1
			gt = l.get("glass_type")
			if not gt:
				raise GlazingError("Layer {0}: a Pane needs a Glass Type".format(i))
			if gt == own_name:
				raise GlazingError("Layer {0}: a Glass Type cannot contain itself".format(i))
			info = lookup(gt)
			if info is None:
				raise GlazingError("Layer {0}: Glass Type {1} does not exist".format(i, gt))
			if info.get("has_layers"):
				raise GlazingError("Layer {0}: {1} has a build-up of its own; panes must be plain glass".format(i, gt))
		elif not l.get("item"):
			raise GlazingError("Layer {0}: a {1} needs an Item".format(i, t))
	if panes < 2:
		raise GlazingError("A build-up needs at least two Pane layers (an insulating or laminated unit); leave it empty for plain glass")
	return round(total, 2)


def _edge_length_m(edges, w_mm, h_mm):
	if edges == "Width Edges":
		return 2 * w_mm / 1000.0
	if edges == "Height Edges":
		return 2 * h_mm / 1000.0
	return 2 * (w_mm + h_mm) / 1000.0


def build(glass_rows, glass_types, edge_processes):
	"""glass_rows: engineering_core.glass_list rows. glass_types: {name: {"layers": [...], "edge_process": name or None}}.
	edge_processes: {name: {"edges","rate_per_m","item"}}.
	Returns {"panes","spacers","interlayers","edges"}: every row has the unit's glass type (`unit`), qty and approx."""
	panes, spacers, films, edges = {}, {}, {}, {}

	def add_pane(unit, comp, w, h, qty, approx, edge_name):
		k = (unit, comp, w, h, approx)
		r = panes.setdefault(k, {"unit": unit, "glass_type": comp, "width_mm": w, "height_mm": h, "qty": 0, "area_m2": 0.0, "approx": approx})
		r["qty"] += qty
		r["area_m2"] = round(r["area_m2"] + w * h / 1e6 * qty, 4)
		ep = edge_processes.get(edge_name) if edge_name else None
		if ep:
			ek = (edge_name, comp, approx)
			e = edges.setdefault(ek, {"edge_process": edge_name, "glass_type": comp, "edges": ep.get("edges") or "All Edges", "length_m": 0.0,
				"rate_per_m": ep.get("rate_per_m") or 0, "item": ep.get("item"), "approx": approx})
			e["length_m"] = round(e["length_m"] + _edge_length_m(e["edges"], w, h) * qty, 3)

	for g in glass_rows:
		unit, qty = g.get("glass_type"), g.get("qty", 1)
		w, h = g["width_mm"], g["height_mm"]
		approx = 1 if g.get("net_area_m2") else 0
		info = glass_types.get(unit) or {}
		layers = info.get("layers") or []
		if not layers:
			add_pane(unit, unit, w, h, qty, approx, info.get("edge_process"))
			continue
		for l in layers:
			if l["layer_type"] == "Pane":
				comp = l["glass_type"]
				add_pane(unit, comp, w, h, qty, approx, (glass_types.get(comp) or {}).get("edge_process") or info.get("edge_process"))
			elif l["layer_type"] == "Spacer":
				inset = l.get("inset_mm") or 0
				sw, sh = w - 2 * inset, h - 2 * inset
				if sw <= 0 or sh <= 0:
					raise GlazingError("Spacer inset {0:g} mm leaves no room in a {1:g} x {2:g} mm unit ({3})".format(inset, w, h, unit))
				k = (unit, l["item"], sw, sh, approx)
				r = spacers.setdefault(k, {"unit": unit, "item": l["item"], "width_mm": sw, "height_mm": sh, "qty": 0, "length_m": 0.0, "approx": approx})
				r["qty"] += qty
				r["length_m"] = round(r["length_m"] + 2 * (sw + sh) / 1000.0 * qty, 3)
			else:
				k = (unit, l["item"], approx)
				r = films.setdefault(k, {"unit": unit, "item": l["item"], "qty": 0, "area_m2": 0.0, "approx": approx})
				r["qty"] += qty
				r["area_m2"] = round(r["area_m2"] + w * h / 1e6 * qty, 4)
	for e in edges.values():
		e["cost"] = round(e["length_m"] * e["rate_per_m"], 2)
	key = lambda r: tuple(str(v) for v in r.values())
	return {"panes": sorted(panes.values(), key=key), "spacers": sorted(spacers.values(), key=key),
		"interlayers": sorted(films.values(), key=key), "edges": sorted(edges.values(), key=key)}


def empty():
	return {"panes": [], "spacers": [], "interlayers": [], "edges": []}


def scale(g, n):
	"""Multiply every quantity, length and area by n (units ordered)."""
	out = {}
	for k, rows in g.items():
		out[k] = []
		for r in rows:
			q = dict(r)
			for f in ("qty", "area_m2", "length_m", "cost"):
				if f in q:
					q[f] = round(q[f] * n, 4) if isinstance(q[f], float) else q[f] * n
			out[k].append(q)
	return out


def concat(parts):
	"""Merge several results (e.g. the units of a combination, or the works of an estimate) into one."""
	out = empty()
	for p in parts:
		for k in out:
			out[k] += p.get(k, [])
	return out


def merge(g):
	"""Combine rows that only differ by the unit/work they came from (same material, same size)."""
	keys = {"panes": ("glass_type", "width_mm", "height_mm", "approx"), "spacers": ("item", "width_mm", "height_mm", "approx"),
		"interlayers": ("item", "approx"), "edges": ("edge_process", "glass_type", "approx")}
	out = {}
	for k, rows in g.items():
		acc = {}
		for r in rows:
			key = tuple(r.get(f) for f in keys[k])
			a = acc.get(key)
			if a is None:
				acc[key] = dict(r)
				continue
			for f in ("qty", "area_m2", "length_m", "cost"):
				if f in r:
					a[f] = round(a[f] + r[f], 4)
		out[k] = list(acc.values())
	return out


def flat_rows(g, gaskets=None):
	"""One list for the Glazing Schedule report: category, material, size, qty, length (m), area (m2), edge cost."""
	rows = []
	for r in g.get("panes", []):
		rows.append({"category": "Pane", "unit": r["unit"], "material": r["glass_type"], "width_mm": r["width_mm"], "height_mm": r["height_mm"],
			"qty": r["qty"], "area_m2": r["area_m2"], "approx": r["approx"]})
	for r in g.get("spacers", []):
		rows.append({"category": "Spacer", "unit": r["unit"], "material": r["item"], "width_mm": r["width_mm"], "height_mm": r["height_mm"],
			"qty": r["qty"], "length_m": r["length_m"], "approx": r["approx"]})
	for r in g.get("interlayers", []):
		rows.append({"category": "Interlayer", "unit": r["unit"], "material": r["item"], "qty": r["qty"], "area_m2": r["area_m2"], "approx": r["approx"]})
	for r in g.get("edges", []):
		rows.append({"category": "Edge processing", "material": "{0} ({1})".format(r["edge_process"], r["edges"]), "unit": r["glass_type"],
			"length_m": r["length_m"], "cost": r["cost"], "approx": r["approx"]})
	for r in gaskets or []:
		rows.append({"category": "Gasket", "material": r["item_code"], "length_m": r["length_m"], "qty": r["pieces"], "unit": r.get("refs")})
	return rows
