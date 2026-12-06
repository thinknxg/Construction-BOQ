"""Row edits behind the drawing editor (pure; operates on lists of plain dicts).

A panel reference is C<col>R<row> for a top-level cell, C1R2.3 / C1R2.3.1 for a part of a split cell (the digits after the
first dot are the sub panel path). All functions return NEW lists; the caller writes them back to the document.
"""
import re

from construction_boq.utils import product_tree

REF = re.compile(r"^C(\d+)R(\d+)((?:\.\d+)*)$")
MAX_PARTS = 8
MAX_DEPTH = 4


class EditError(ValueError):
	pass


def parse_ref(ref):
	m = REF.match(ref or "")
	if not m:
		raise EditError("'{0}' is not a panel reference".format(ref))
	return int(m.group(1)), int(m.group(2)), m.group(3).lstrip(".")


def _find(cells, subs, ref):
	c, r, path = parse_ref(ref)
	if not path:
		row = next((x for x in cells if x["column_no"] == c and x["row_no"] == r), None)
	else:
		row = next((x for x in subs if x["cell_column"] == c and x["cell_row"] == r and x["path"] == path), None)
	if row is None:
		raise EditError("Panel {0} does not exist".format(ref))
	return row, (c, r, path)


def split(cells, subs, ref, direction, parts):
	"""Split a (leaf) panel into `parts` equal parts. The parent's panel settings are copied to every part."""
	if direction not in ("Vertical", "Horizontal"):
		raise EditError("Choose Vertical or Horizontal")
	parts = int(parts)
	if not 2 <= parts <= MAX_PARTS:
		raise EditError("A panel can be split into 2 to {0} parts".format(MAX_PARTS))
	cells, subs = [dict(x) for x in cells], [dict(x) for x in subs]
	row, (c, r, path) = _find(cells, subs, ref)
	if row.get("split"):
		raise EditError("{0} is already split; remove its split first".format(ref))
	if len(path.split(".")) >= MAX_DEPTH if path else False:
		raise EditError("Splits can be nested {0} levels deep".format(MAX_DEPTH))
	row["split"] = direction
	for i in range(1, parts + 1):
		child = {k: row.get(k) for k in product_tree.ATTRS}
		child.update({"cell_column": c, "cell_row": r, "path": (path + "." if path else "") + str(i), "size": 0, "split": ""})
		subs.append(child)
	return cells, subs


def unsplit(cells, subs, ref):
	"""Remove a panel's split and every part below it; the panel becomes a single panel again, keeping the settings of its first part."""
	cells, subs = [dict(x) for x in cells], [dict(x) for x in subs]
	row, (c, r, path) = _find(cells, subs, ref)
	if not row.get("split"):
		raise EditError("{0} is not split".format(ref))
	prefix = (path + "." if path else "")
	first = next((s for s in subs if s["cell_column"] == c and s["cell_row"] == r and s["path"] == prefix + "1"), None)
	if first:
		for k in product_tree.ATTRS:
			row[k] = first.get(k)
	row["split"] = ""
	subs = [s for s in subs if not (s["cell_column"] == c and s["cell_row"] == r and s["path"].startswith(prefix) and s["path"] != path)]
	return cells, subs


def set_attrs(cells, subs, ref, values):
	"""Change panel settings (opening type, direction, glass ...) of a leaf panel. Empty string clears a setting."""
	bad = [k for k in values if k not in product_tree.ATTRS]
	if bad:
		raise EditError("Cannot set {0}".format(", ".join(bad)))
	cells, subs = [dict(x) for x in cells], [dict(x) for x in subs]
	row, _ = _find(cells, subs, ref)
	if row.get("split"):
		raise EditError("{0} is split; change its parts instead".format(ref))
	for k, v in values.items():
		row[k] = v or None
	return cells, subs


def apply_plan(columns, cells, subs, plan):
	"""Write the size updates of product_geometry.plan_move to plain row lists."""
	columns, cells, subs = [dict(x) for x in columns], [dict(x) for x in cells], [dict(x) for x in subs]
	for no, w in plan["columns"].items():
		next(c for c in columns if c["column_no"] == no)["width"] = w
	for (c, r), h in plan["cells"].items():
		next(x for x in cells if x["column_no"] == c and x["row_no"] == r)["height"] = h
	for (c, r, path), size in plan["subpanels"].items():
		next(x for x in subs if x["cell_column"] == c and x["cell_row"] == r and x["path"] == path)["size"] = size
	return columns, cells, subs
