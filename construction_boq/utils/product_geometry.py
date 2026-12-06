"""Product Designer geometry (pure Python, no database).

Layout model (all dimensions in cm, origin top-left, y grows downward):

	overall W x H
	frame profile width f on every side            -> inner area
	columns[i] = {"width": cm or None}              -> vertical mullions of width m between columns
	cells[i]   = [{"height": cm or None, ...}]       -> horizontal transoms of width t between cells in a column

A dimension left blank (None / 0) is distributed equally over the blank ones; a dimension entered manually is
kept. The clear panel sizes returned are the openings between profile faces (before glazing deductions, which are
system-specific rules handled in the engineering phase).

Phase 3b additions
	Nested splits: a cell (or any child) may carry "split": "Vertical" | "Horizontal" and "children": [node, ...]; every
	child has an optional "size" (cm along the split direction, blank = equal share) and the same panel attributes as a
	cell, and may be split again. Leaf panels get a "ref" such as C2R1 or C2R1.2.1 and a "path" ("2.1").
	Arched frames: shape = {"type": "Arch Top", "rise": cm, ...panel attributes} puts a segmental arch panel ("ARCH")
	above a springing transom; the rectangular grid sits below it. Rise is limited to half the inner width (semicircle).
"""
import math
TOL = 0.05


class LayoutError(ValueError):
	pass


def _r(v):
	return round(float(v) + 0.0, 2)


def distribute(total, sizes):
	"""total: available length; sizes: list of manual sizes or None/0 for 'auto'. Returns resolved sizes."""
	manual = [float(s) if s else None for s in sizes]
	fixed = sum(s for s in manual if s)
	free = [i for i, s in enumerate(manual) if not s]
	if any(s is not None and s < 0 for s in manual):
		raise LayoutError("Dimensions cannot be negative")
	if free:
		rest = total - fixed
		if rest <= 0:
			raise LayoutError("Manual dimensions ({0:g}) leave no room ({1:g} available)".format(fixed, total))
		share = rest / len(free)
		return [_r(share) if s is None else _r(s) for s in manual]
	if abs(fixed - total) > TOL:
		raise LayoutError("Dimensions add up to {0:g} but {1:g} is available".format(fixed, total))
	return [_r(s) for s in manual]

SHAPES = ("Rectangle", "Arch Top")
SPLITS = ("Vertical", "Horizontal")


def arch_metrics(chord, rise, frame=0.0):
	"""Segmental arch of the given chord and rise (same unit). Returns radius, centre angle, arc length (inner and the
	concentric outer arc offset by the frame width) and the segment area."""
	chord, rise = float(chord), float(rise)
	if chord <= 0 or rise <= 0:
		raise LayoutError("Arch chord and rise must be greater than zero")
	if rise > chord / 2 + TOL:
		raise LayoutError("Arch rise {0:g} is more than half the width {1:g} (a semicircle is the maximum)".format(rise, chord))
	r = (chord * chord) / (8 * rise) + rise / 2
	theta = 2 * math.asin(min(1.0, chord / (2 * r)))
	if rise > r:  # beyond a semicircle cannot happen here, guard against rounding
		theta = 2 * math.pi - theta
	area = r * r * (theta - math.sin(theta)) / 2
	return {"radius": r, "angle": theta, "arc": r * theta, "arc_outer": (r + float(frame)) * theta, "area": area}


def _node_attrs(node):
	return {k: v for k, v in node.items() if k not in ("children", "size", "split", "cells", "width", "height")}


def _split(rect, node, mw, tw, out, col, row, path):
	x, y, w, h = rect
	kids = node.get("children") or []
	kind = node.get("split")
	if not kind or not kids:
		p = _node_attrs(node)
		p.update({"column_no": col, "row_no": row, "x": _r(x), "y": _r(y), "width": _r(w), "height": _r(h), "path": ".".join(map(str, path)),
			"ref": "C{0}R{1}".format(col, row) + ("." + ".".join(map(str, path)) if path else "")})
		out["panels"].append(p)
		return
	if kind not in SPLITS:
		raise LayoutError("Unknown split {0}".format(kind))
	n = len(kids)
	nref = "C{0}R{1}".format(col, row) + ("." + ".".join(map(str, path)) if path else "")
	if kind == "Vertical":
		sizes = distribute(w - (n - 1) * mw, [k.get("size") for k in kids])
		out.setdefault("nodes", []).append({"ref": nref, "split": kind, "sizes": sizes})
		cx = x
		for i, (kid, sz) in enumerate(zip(kids, sizes), 1):
			_split((cx, y, sz, h), kid, mw, tw, out, col, row, path + [i])
			cx += sz
			if i < n:
				out["mullions"].append({"x": _r(cx), "y": _r(y), "w": _r(mw), "h": _r(h), "nested": True, "column_no": col, "kind": "split", "node": nref, "index": i})
				cx += mw
	else:
		sizes = distribute(h - (n - 1) * tw, [k.get("size") for k in kids])
		out.setdefault("nodes", []).append({"ref": nref, "split": kind, "sizes": sizes})
		cy = y
		for i, (kid, sz) in enumerate(zip(kids, sizes), 1):
			_split((x, cy, w, sz), kid, mw, tw, out, col, row, path + [i])
			cy += sz
			if i < n:
				out["transoms"].append({"x": _r(x), "y": _r(cy), "w": _r(w), "h": _r(tw), "column_no": col, "nested": True, "kind": "split", "node": nref, "index": i})
				cy += tw


def build_layout(width, height, frame, mullion, columns, transom=None, shape=None):
	"""columns: [{"width": x|None, "cells": [node, ...]}] where a node is a panel's attributes (opening_type, direction,
	glass_type ...) plus "height" (top-level cells) and optionally "split" / "children" (see module doc).
	shape: None / {"type": "Rectangle"} or {"type": "Arch Top", "rise": cm, ...attributes of the arch panel}.
	Returns {"width","height","frame","inner","mullions","transoms","columns","panels","shape",...}."""
	width, height, frame, mullion = float(width or 0), float(height or 0), float(frame or 0), float(mullion or 0)
	transom = mullion if transom is None else float(transom or 0)
	if width <= 0 or height <= 0:
		raise LayoutError("Overall width and height must be greater than zero")
	if not columns:
		raise LayoutError("At least one column is required")
	iw, ih = width - 2 * frame, height - 2 * frame
	if iw <= 0 or ih <= 0:
		raise LayoutError("The frame is wider than the product")
	shape = dict(shape or {})
	stype = shape.get("type") or "Rectangle"
	if stype not in SHAPES:
		raise LayoutError("Unknown frame shape {0}".format(stype))
	arch, top = None, frame
	if stype == "Arch Top":
		arch = arch_metrics(iw, shape.get("rise") or 0, frame)
		top = frame + float(shape["rise"]) + transom          # grid starts below the springing transom
	gh = height - frame - top                                   # grid height
	if gh <= 0:
		raise LayoutError("The arch leaves no room for the panels below it")

	n = len(columns)
	widths = distribute(iw - (n - 1) * mullion, [c.get("width") for c in columns])
	out = {"width": _r(width), "height": _r(height), "frame": _r(frame), "inner": {"x": _r(frame), "y": _r(frame), "w": _r(iw), "h": _r(ih)},
		"mullion_w": _r(mullion), "transom_w": _r(transom), "mullions": [], "transoms": [], "columns": [], "panels": [],
		"shape": stype, "grid": {"x": _r(frame), "y": _r(top), "w": _r(iw), "h": _r(gh)}}
	if arch:
		a = {k: round(v, 3) for k, v in arch.items()}
		a["rise"] = _r(shape["rise"])
		out["arch"] = a
		p = _node_attrs(shape)
		p.pop("type", None); p.pop("rise", None)
		p.update({"column_no": 0, "row_no": 0, "x": _r(frame), "y": _r(frame), "width": _r(iw), "height": _r(shape["rise"]), "path": "", "ref": "ARCH", "shape": "Arch",
			"net_area_cm2": round(arch["area"], 2), "radius": round(arch["radius"], 3)})
		out["panels"].append(p)
		out["transoms"].append({"x": _r(frame), "y": _r(frame + float(shape["rise"])), "w": _r(iw), "h": _r(transom), "column_no": 0, "springing": True})
	x = frame
	for ci, col in enumerate(columns):
		cells = col.get("cells") or []
		if not cells:
			raise LayoutError("Column {0} has no panels".format(ci + 1))
		k = len(cells)
		heights = distribute(gh - (k - 1) * transom, [c.get("height") for c in cells])
		out["columns"].append({"no": ci + 1, "x": _r(x), "width": widths[ci], "heights": heights})
		y = top
		for ri, cell in enumerate(cells):
			_split((x, y, widths[ci], heights[ri]), cell, mullion, transom, out, ci + 1, ri + 1, [])
			y += heights[ri]
			if ri < k - 1:
				out["transoms"].append({"x": _r(x), "y": _r(y), "w": widths[ci], "h": _r(transom), "column_no": ci + 1, "kind": "row", "index": ri + 1})
				y += transom
		x += widths[ci]
		if ci < n - 1:
			out["mullions"].append({"x": _r(x), "y": _r(top), "w": _r(mullion), "h": _r(gh), "kind": "col", "index": ci + 1})
			x += mullion
	return out


def move_divider(sizes, index, delta, minimum=0.0):
	"""Drag the divider between item `index` and `index+1` by `delta` (cm, positive = right / down): the two neighbours
	trade size, everything else is untouched. sizes are the RESOLVED sizes. The move is clamped so neither neighbour
	falls below `minimum`. Returns (new_sizes, applied_delta)."""
	if not 0 <= index < len(sizes) - 1:
		raise LayoutError("There is no divider {0}".format(index))
	a, b = float(sizes[index]), float(sizes[index + 1])
	delta = max(minimum - a, min(delta, b - minimum))
	out = list(map(float, sizes))
	out[index], out[index + 1] = _r(a + delta), _r(b - delta)
	return out, _r(delta)


def plan_move(layout, divider, delta, minimum=5.0):
	"""Dragging a divider of a resolved layout by `delta` cm (right / down positive). Returns the size updates to write to the
	design rows: {"columns": {column_no: width}, "cells": {(column_no, row_no): height}, "subpanels": {(cell_col, cell_row, path): size},
	"applied": cm actually moved}. divider = {"kind": "col" | "row" | "split", "index", "column_no", "node"}.
	Only the two neighbours of the divider get a manual size; the rest of the layout is untouched."""
	kind, idx = divider.get("kind"), int(divider.get("index") or 0)
	out = {"columns": {}, "cells": {}, "subpanels": {}}
	if kind == "col":
		sizes = [c["width"] for c in layout["columns"]]
		new, applied = move_divider(sizes, idx - 1, delta, minimum)
		out["columns"] = {idx: new[idx - 1], idx + 1: new[idx]}
	elif kind == "row":
		col = int(divider.get("column_no"))
		sizes = layout["columns"][col - 1]["heights"]
		new, applied = move_divider(sizes, idx - 1, delta, minimum)
		out["cells"] = {(col, idx): new[idx - 1], (col, idx + 1): new[idx]}
	elif kind == "split":
		node = next((n for n in layout.get("nodes", []) if n["ref"] == divider.get("node")), None)
		if not node:
			raise LayoutError("Unknown split {0}".format(divider.get("node")))
		new, applied = move_divider(node["sizes"], idx - 1, delta, minimum)
		head, _, tail = node["ref"].partition(".")
		c, r = head[1:].split("R")
		for i in (idx, idx + 1):
			out["subpanels"][(int(c), int(r), (tail + "." if tail else "") + str(i))] = new[i - 1]
	else:
		raise LayoutError("This divider cannot be dragged")
	out["applied"] = applied
	return out
