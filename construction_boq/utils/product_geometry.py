"""Product Designer geometry (pure Python, no database).

Layout model (all dimensions in cm, origin top-left, y grows downward):

	overall W x H
	frame profile width f on every side            -> inner area
	columns[i] = {"width": cm or None}              -> vertical mullions of width m between columns
	cells[i]   = [{"height": cm or None, ...}]       -> horizontal transoms of width t between cells in a column

A dimension left blank (None / 0) is distributed equally over the blank ones; a dimension entered manually is
kept. The clear panel sizes returned are the openings between profile faces (before glazing deductions, which are
system-specific rules handled in the engineering phase).
"""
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


def build_layout(width, height, frame, mullion, columns, transom=None):
	"""columns: [{"width": x|None, "cells": [{"height": y|None, "opening_type":..., "direction":..., "glass_type":...}]}].
	Returns {"width","height","frame","inner":{x,y,w,h},"mullions":[...],"transoms":[...],"columns":[...],"panels":[...]}."""
	width, height, frame, mullion = float(width or 0), float(height or 0), float(frame or 0), float(mullion or 0)
	transom = mullion if transom is None else float(transom or 0)
	if width <= 0 or height <= 0:
		raise LayoutError("Overall width and height must be greater than zero")
	if not columns:
		raise LayoutError("At least one column is required")
	iw, ih = width - 2 * frame, height - 2 * frame
	if iw <= 0 or ih <= 0:
		raise LayoutError("The frame is wider than the product")

	n = len(columns)
	widths = distribute(iw - (n - 1) * mullion, [c.get("width") for c in columns])
	out = {"width": _r(width), "height": _r(height), "frame": _r(frame), "inner": {"x": _r(frame), "y": _r(frame), "w": _r(iw), "h": _r(ih)},
		"mullion_w": _r(mullion), "transom_w": _r(transom), "mullions": [], "transoms": [], "columns": [], "panels": []}
	x = frame
	for ci, col in enumerate(columns):
		cells = col.get("cells") or []
		if not cells:
			raise LayoutError("Column {0} has no panels".format(ci + 1))
		k = len(cells)
		heights = distribute(ih - (k - 1) * transom, [c.get("height") for c in cells])
		out["columns"].append({"no": ci + 1, "x": _r(x), "width": widths[ci]})
		y = frame
		for ri, cell in enumerate(cells):
			p = dict(cell)
			p.update({"column_no": ci + 1, "row_no": ri + 1, "x": _r(x), "y": _r(y), "width": widths[ci], "height": heights[ri]})
			out["panels"].append(p)
			y += heights[ri]
			if ri < k - 1:
				out["transoms"].append({"x": _r(x), "y": _r(y), "w": widths[ci], "h": _r(transom), "column_no": ci + 1})
				y += transom
		x += widths[ci]
		if ci < n - 1:
			out["mullions"].append({"x": _r(x), "y": _r(frame), "w": _r(mullion), "h": _r(ih)})
			x += mullion
	return out
