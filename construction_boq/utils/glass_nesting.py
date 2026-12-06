"""Two-dimensional glass sheet nesting (pure; no database).

Rectangular panes are packed onto stock sheets with a guillotine heuristic: every cut runs edge to edge of the free
rectangle it splits, which is how a glass cutting table works. Several orderings, fit rules and split rules run (with and
without rotation when the glass allows it) and the best layout wins: fewest sheets, then least offcut spread.
This is a heuristic: it does not prove an optimum, and it nests the bounding rectangle of curved glass.

A sheet has a trim (unusable border, all sides) and the pieces keep `gap` mm between them (cutting wheel / safety clearance).
Sizes in mm. A piece: {"width_mm","height_mm","qty", + any labels}; "rotate": False keeps it unrotated (patterned or coated glass).
"""
import itertools


class NestingError(ValueError):
	pass


def expand(rows):
	out = []
	for r in rows:
		if r["width_mm"] <= 0 or r["height_mm"] <= 0:
			raise NestingError("Pane sizes must be positive")
		for _ in range(int(round(r.get("qty", 1)))):
			out.append({k: v for k, v in r.items() if k != "qty"})
	return out


ORDERS = {
	"area": lambda p: -(p["width_mm"] * p["height_mm"]),
	"long side": lambda p: -max(p["width_mm"], p["height_mm"]),
	"height": lambda p: -p["height_mm"],
	"width": lambda p: -p["width_mm"],
	"perimeter": lambda p: -(p["width_mm"] + p["height_mm"]),
}
FITS = ("short side", "area")
SPLITS = ("horizontal", "vertical", "shorter leftover", "longer leftover")


def _split(free, pw, ph, rule):
	x, y, w, h = free
	lw, lh = w - pw, h - ph
	if rule == "horizontal":
		horizontal = True
	elif rule == "vertical":
		horizontal = False
	elif rule == "shorter leftover":
		horizontal = lw < lh
	else:
		horizontal = lw >= lh
	if horizontal:
		a, b = (x + pw, y, lw, ph), (x, y + ph, w, lh)
	else:
		a, b = (x + pw, y, lw, h), (x, y + ph, pw, lh)
	return [r for r in (a, b) if r[2] > 0 and r[3] > 0]


def _score(free, pw, ph, fit):
	lw, lh = free[2] - pw, free[3] - ph
	return (min(lw, lh), max(lw, lh)) if fit == "short side" else (free[2] * free[3], min(lw, lh))


def _pack(pieces, sheet_w, sheet_h, trim, gap, order, fit, split, rotate_ok):
	uw, uh = sheet_w - 2 * trim + gap, sheet_h - 2 * trim + gap
	sheets = []

	def new_sheet():
		s = {"free": [(trim, trim, uw, uh)], "placements": []}
		sheets.append(s)
		return s

	for p in sorted(pieces, key=ORDERS[order]):
		w, h = p["width_mm"], p["height_mm"]
		options = [(w, h, False)]
		if rotate_ok and p.get("rotate", True) and w != h:
			options.append((h, w, True))
		best = None
		for si, s in enumerate(sheets):
			for fi, f in enumerate(s["free"]):
				for pw, ph, rot in options:
					if pw + gap <= f[2] + 1e-9 and ph + gap <= f[3] + 1e-9:
						sc = (si,) + _score(f, pw + gap, ph + gap, fit)
						if best is None or sc < best[0]:
							best = (sc, si, fi, pw, ph, rot)
			if best:                                  # use the earliest sheet that takes the piece
				break
		if best is None:
			s = new_sheet()
			f = s["free"][0]
			for pw, ph, rot in options:
				if pw + gap <= f[2] + 1e-9 and ph + gap <= f[3] + 1e-9:
					sc = (len(sheets) - 1,) + _score(f, pw + gap, ph + gap, fit)
					if best is None or sc < best[0]:
						best = (sc, len(sheets) - 1, 0, pw, ph, rot)
			if best is None:
				raise NestingError("A {0:g} x {1:g} mm pane does not fit a {2:g} x {3:g} mm sheet (trim {4:g} mm)".format(w, h, sheet_w, sheet_h, trim))
		_sc, si, fi, pw, ph, rot = best
		s = sheets[si]
		f = s["free"].pop(fi)
		s["placements"].append({"x": f[0], "y": f[1], "w": pw, "h": ph, "rotated": rot,
			"label": p.get("label") or "", "glass_type": p.get("glass_type")})
		s["free"] += _split(f, pw + gap, ph + gap, split)
	return sheets


def _fill(pieces, sheet_w, sheet_h, trim, gap, order, fit, split, rotate_ok):
	"""Pack as many pieces as fit on ONE fixed sheet. Returns (placements, free rectangles, unplaced pieces)."""
	uw, uh = sheet_w - 2 * trim + gap, sheet_h - 2 * trim + gap
	free, placed, left = [(trim, trim, uw, uh)], [], []
	if uw <= gap or uh <= gap:
		return placed, free, list(pieces)
	for p in sorted(pieces, key=ORDERS[order]):
		w, h = p["width_mm"], p["height_mm"]
		options = [(w, h, False)]
		if rotate_ok and p.get("rotate", True) and w != h:
			options.append((h, w, True))
		best = None
		for fi, f in enumerate(free):
			for pw, ph, rot in options:
				if pw + gap <= f[2] + 1e-9 and ph + gap <= f[3] + 1e-9:
					sc = _score(f, pw + gap, ph + gap, fit)
					if best is None or sc < best[0]:
						best = (sc, fi, pw, ph, rot)
		if best is None:
			left.append(p)
			continue
		_sc, fi, pw, ph, rot = best
		f = free.pop(fi)
		placed.append({"x": f[0], "y": f[1], "w": pw, "h": ph, "rotated": rot, "label": p.get("label") or "", "glass_type": p.get("glass_type")})
		free += _split(f, pw + gap, ph + gap, split)
	return placed, free, left


def fill_remnant(pieces, w, h, trim=0.0, gap=0.0, allow_rotate=True):
	"""Best use of ONE offcut: the variant that places the most glass area. Returns (sheet dict or None, unplaced pieces)."""
	best = None
	for order, fit, split, rot in itertools.product(ORDERS, FITS, SPLITS, (False, True) if allow_rotate else (False,)):
		placed, free, left = _fill(pieces, w, h, trim, gap, order, fit, split, rot)
		area = sum(p["w"] * p["h"] for p in placed)
		if placed and (best is None or area > best[0]):
			best = (area, placed, free, left)
	if best is None:
		return None, list(pieces)
	area, placed, free, left = best
	return {"width_mm": w, "height_mm": h, "placements": sorted(placed, key=lambda p: (p["y"], p["x"])), "used_area_m2": round(area / 1e6, 4),
		"utilisation_percent": round(area / (w * h) * 100, 2), "largest_offcut_mm": _largest(free, gap), "free": free}, left


def nest_with_remnants(pieces, sheet_w, sheet_h, remnants=(), trim=0.0, gap=0.0, allow_rotate=True):
	"""Use the offcuts first (smallest first), then new stock sheets for what is left.
	remnants: [(width_mm, height_mm, name)]. Returns {"sheets": [...], "summary": {...}}; each sheet has source Remnant / Stock and, for
	a remnant, its "remnant" name. Sheets are numbered in that order."""
	left = list(pieces)
	sheets = []
	for w, h, name in sorted(remnants, key=lambda r: r[0] * r[1]):
		if not left:
			break
		sh, left = fill_remnant(left, w, h, trim, gap, allow_rotate)
		if sh:
			sh.update({"source": "Remnant", "remnant": name})
			sheets.append(sh)
	stock = nest(left, sheet_w, sheet_h, trim, gap, allow_rotate) if left else {"sheets": []}
	for s in stock["sheets"]:
		s.update({"source": "Stock", "remnant": None})
		sheets.append(s)
	for i, s in enumerate(sheets, 1):
		s["sheet_no"] = i
		s.pop("free", None)
	used = sum(s["used_area_m2"] for s in sheets)
	total = sum(s["width_mm"] * s["height_mm"] for s in sheets) / 1e6
	n_stock = sum(1 for s in sheets if s["source"] == "Stock")
	summary = {"sheets": len(sheets), "stock_sheets": n_stock, "remnant_sheets": len(sheets) - n_stock, "pieces": len(pieces),
		"pane_area_m2": round(used, 4), "sheet_area_m2": round(total, 4), "utilisation_percent": round(used / total * 100, 2) if total else 0,
		"waste_m2": round(total - used, 4)}
	return {"sheets": sheets, "summary": summary}


def nest(pieces, sheet_w, sheet_h, trim=0.0, gap=0.0, allow_rotate=True):
	"""pieces: flat list from expand(). Returns {"sheets": [...], "summary": {...}}."""
	if sheet_w <= 0 or sheet_h <= 0 or trim < 0 or gap < 0 or 2 * trim >= min(sheet_w, sheet_h):
		raise NestingError("Check the sheet size, trim and gap")
	if not pieces:
		return {"sheets": [], "summary": _summary([], sheet_w, sheet_h)}
	best = None
	for order, fit, split, rot in itertools.product(ORDERS, FITS, SPLITS, (False, True) if allow_rotate else (False,)):
		try:
			sheets = _pack(pieces, sheet_w, sheet_h, trim, gap, order, fit, split, rot)
		except NestingError:
			if rot == (allow_rotate and True):
				raise
			continue
		largest = [max((f[2] * f[3] for f in s["free"]), default=0) for s in sheets]
		key = (len(sheets), -(largest[-1] if largest else 0), -sum(largest))   # fewer sheets; then a big offcut left on the last sheet
		if best is None or key < best[0]:
			best = (key, sheets)
	if best is None:
		raise NestingError("No layout found")
	out = []
	for i, s in enumerate(best[1], 1):
		area = sum(p["w"] * p["h"] for p in s["placements"]) / 1e6
		out.append({"sheet_no": i, "width_mm": sheet_w, "height_mm": sheet_h, "placements": sorted(s["placements"], key=lambda p: (p["y"], p["x"])),
			"used_area_m2": round(area, 4), "utilisation_percent": round(area / (sheet_w * sheet_h / 1e6) * 100, 2),
			"largest_offcut_mm": _largest(s["free"], gap)})
	return {"sheets": out, "summary": _summary(out, sheet_w, sheet_h, len(pieces))}


def _largest(free, gap):
	if not free:
		return [0, 0]
	f = max(free, key=lambda r: r[2] * r[3])
	return [round(max(f[2] - gap, 0), 1), round(max(f[3] - gap, 0), 1)]


def _summary(sheets, w, h, n=0):
	used = sum(s["used_area_m2"] for s in sheets)
	total = len(sheets) * w * h / 1e6
	return {"sheets": len(sheets), "pieces": n, "pane_area_m2": round(used, 4), "sheet_area_m2": round(total, 4),
		"utilisation_percent": round(used / total * 100, 2) if total else 0, "waste_m2": round(total - used, 4),
		"lower_bound_sheets": 0}


def lower_bound(pieces, sheet_w, sheet_h, trim=0.0):
	"""Fewest sheets any layout can need, by area (the real figure is usually higher)."""
	usable = (sheet_w - 2 * trim) * (sheet_h - 2 * trim)
	area = sum(p["width_mm"] * p["height_mm"] for p in pieces)
	return int(-(-area // usable)) if usable > 0 else 0


def svg(sheet, scale=None, labels=True):
	"""One sheet as an SVG string (millimetres scaled to about 640 px wide)."""
	k = scale or 640.0 / sheet["width_mm"]
	w, h = sheet["width_mm"] * k, sheet["height_mm"] * k
	parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {0:.1f} {1:.1f}" width="{0:.0f}" height="{1:.0f}">'.format(w, h),
		'<rect x="0" y="0" width="{0:.1f}" height="{1:.1f}" fill="#f4f6f8" stroke="#555"/>'.format(w, h)]
	for p in sheet["placements"]:
		parts.append('<rect x="{:.1f}" y="{:.1f}" width="{:.1f}" height="{:.1f}" fill="#cfe8f6" stroke="#1d5f8a"/>'.format(p["x"] * k, p["y"] * k, p["w"] * k, p["h"] * k))
		if labels and p["w"] * k > 46 and p["h"] * k > 22:
			parts.append('<text x="{:.1f}" y="{:.1f}" font-size="10" text-anchor="middle" fill="#123">{}x{}{}</text>'.format(
				(p["x"] + p["w"] / 2) * k, (p["y"] + p["h"] / 2) * k + 3, "{:g}".format(p["w"]), "{:g}".format(p["h"]), " R" if p.get("rotated") else ""))
	parts.append("</svg>")
	return "".join(parts)
