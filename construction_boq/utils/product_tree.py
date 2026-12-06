"""Turns the flat Product Design rows (cells + subpanels) into the nested structure product_geometry.build_layout expects,
and checks the tree (pure; no database).

cells     : {"column_no","row_no","height","split", + panel attributes}
subpanels : {"cell_column","cell_row","path","size","split", + panel attributes}   path "1", "2", "2.1" ... (child index chain)
A node with a split needs children 1..k (k >= 2) and nothing else; a node without a split must have no children.
Panel attributes only matter on leaves (a split node is just a container).
"""
ATTRS = ("opening_type", "direction", "glass_type", "hardware_set", "handle_item", "handle_position", "lock_item")
SPLITS = ("", None, "Vertical", "Horizontal")


def _attrs(row):
	return {k: row.get(k) or None for k in ATTRS}


def _parts(path):
	return [int(x) for x in str(path or "").split(".") if x != ""]


def build_columns(columns, cells, subpanels):
	"""Returns (columns_for_build_layout, errors). Errors are readable strings; when there are any the columns are partial."""
	errs = []
	kids = {}
	for r in subpanels or []:
		try:
			path = _parts(r.get("path"))
		except ValueError:
			errs.append("Sub panel {0}.{1} path '{2}' is not a chain of numbers like 2.1".format(r.get("cell_column"), r.get("cell_row"), r.get("path")))
			continue
		if not path:
			errs.append("Sub panel of C{0}R{1} has no path".format(r.get("cell_column"), r.get("cell_row")))
			continue
		key = (r.get("cell_column"), r.get("cell_row"))
		if tuple(path) in kids.setdefault(key, {}):
			errs.append("C{0}R{1}: sub panel {2} is listed twice".format(key[0], key[1], ".".join(map(str, path))))
			continue
		kids[key][tuple(path)] = r
	for r in subpanels or []:
		if r.get("split") not in SPLITS:
			errs.append("Sub panel {0}: unknown split {1}".format(r.get("path"), r.get("split")))

	cell_keys = {(c["column_no"], c["row_no"]) for c in cells}
	for key in kids:
		if key not in cell_keys:
			errs.append("Sub panels refer to C{0}R{1}, which does not exist".format(*key))
	used = set()

	def node(key, row, path):
		out = _attrs(row)
		split = row.get("split") or None
		own = kids.get(key, {})
		prefix = tuple(path)
		children = sorted(p for p in own if len(p) == len(prefix) + 1 and p[:len(prefix)] == prefix)
		ref = "C{0}R{1}".format(*key) + ("." + ".".join(map(str, path)) if path else "")
		if split not in ("Vertical", "Horizontal"):
			if children:
				errs.append("{0} has sub panels but no split direction".format(ref))
			return out
		nums = [p[-1] for p in children]
		if len(nums) < 2 or nums != list(range(1, len(nums) + 1)):
			errs.append("{0} is split {1}: it needs sub panels numbered 1, 2 ... (at least two); found {2}".format(ref, split.lower(), nums or "none"))
			return out
		out["split"] = split
		out["children"] = []
		for p in children:
			used.add(p)
			child = own[p]
			c = node(key, child, list(p))
			if child.get("size"):
				c["size"] = float(child["size"])
			out["children"].append(c)
		return out

	by_col = {}
	for c in cells:
		n = node((c["column_no"], c["row_no"]), c, [])
		n["height"] = float(c["height"]) if c.get("height") else None
		by_col.setdefault(c["column_no"], []).append((c["row_no"], n))
	cols = []
	for col in columns:
		cols.append({"width": float(col["width"]) if col.get("width") else None,
			"cells": [n for _r, n in sorted(by_col.get(col["column_no"], []), key=lambda t: t[0])]})
	for key, own in kids.items():
		for p in own:
			if p not in used and key in cell_keys:
				errs.append("C{0}R{1}: sub panel {2} has no split parent".format(key[0], key[1], ".".join(map(str, p))))
	return cols, errs


def leaf_refs(layout):
	"""{ref: panel} of the resolved layout."""
	return {p["ref"]: p for p in layout["panels"]}
