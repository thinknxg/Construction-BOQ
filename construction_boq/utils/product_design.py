"""Product Design services that need the database (geometry itself is pure: product_geometry / product_drawing)."""
import frappe
from frappe import _
from frappe.utils import flt

from construction_boq.utils import product_combo, product_drawing, product_edit, product_geometry, product_tree

DEFAULT_PROFILE_MM = 50.0


def profile_widths_cm(profile_system):
	"""(frame, mullion) face widths in cm from the Profile System; 5 cm when not configured."""
	vals = frappe.db.get_value("Profile System", profile_system, ["frame_width_mm", "mullion_width_mm"], as_dict=True) if profile_system else None
	f = flt(vals.frame_width_mm) if vals and flt(vals.frame_width_mm) else DEFAULT_PROFILE_MM
	m = flt(vals.mullion_width_mm) if vals and flt(vals.mullion_width_mm) else DEFAULT_PROFILE_MM
	return f / 10.0, m / 10.0


def opening_symbols():
	return dict(frappe.get_all("Opening Type", fields=["name", "symbol"], as_list=True))


def normalise(doc):
	"""Validate numbering and order the child rows. Raises frappe.ValidationError."""
	nos = [c.column_no for c in doc.columns]
	if not nos:
		frappe.throw(_("Add at least one column (use Quick Layout)"))
	if sorted(nos) != list(range(1, len(nos) + 1)):
		frappe.throw(_("Column numbers must be 1..{0} without gaps or duplicates").format(len(nos)))
	seen = set()
	for c in doc.cells:
		if c.column_no not in nos:
			frappe.throw(_("Panel row {0}: column {1} does not exist").format(c.idx, c.column_no))
		if (c.column_no, c.row_no) in seen:
			frappe.throw(_("Panel row {0}: column {1} row {2} is duplicated").format(c.idx, c.column_no, c.row_no))
		if c.row_no < 1:
			frappe.throw(_("Panel row {0}: row must be 1 or more").format(c.idx))
		seen.add((c.column_no, c.row_no))
	doc.columns.sort(key=lambda r: r.column_no)
	doc.cells.sort(key=lambda r: (r.column_no, r.row_no))
	for i, r in enumerate(doc.columns, 1):
		r.idx = i
	for i, r in enumerate(doc.cells, 1):
		r.idx = i


def _row(r, keys):
	return {k: r.get(k) for k in keys}


CELL_KEYS = ("column_no", "row_no", "height", "split") + product_tree.ATTRS
SUB_KEYS = ("cell_column", "cell_row", "path", "size", "split") + product_tree.ATTRS


def _movable():
	return {o.name for o in frappe.get_all("Opening Type", filters={"is_movable": 1}, fields=["name"])}


def _fill_defaults(layout, doc, movable):
	"""Panels without their own glass / handle / lock take the design defaults (handle and lock only on movable openings)."""
	for p in layout["panels"]:
		if not p.get("glass_type"):
			shaped = p.get("shape") in ("Arch", "Slope", "Ellipse")
			p["glass_type"] = (doc.arch_glass_type if shaped and doc.get("arch_glass_type") else None) or doc.get("default_glass_type") or None
		if p.get("opening_type") in movable:
			if not p.get("handle_item") and doc.get("default_handle_item"):
				p["handle_item"] = doc.default_handle_item
			if not p.get("lock_item") and doc.get("default_lock_item"):
				p["lock_item"] = doc.default_lock_item
		else:
			p["handle_item"] = p["lock_item"] = p["handle_position"] = None


def shape_for(doc):
	shape = doc.get("frame_shape") or "Rectangle"
	if shape == "Rectangle":
		return None
	return {"type": shape, "rise": flt(doc.get("arch_rise")), "side": doc.get("rake_side") or "Left",
		"opening_type": doc.get("arch_opening_type") or "Fixed", "glass_type": doc.get("arch_glass_type") or None}


def is_combo(doc):
	return doc.get("design_kind") == "Combination"


def combo_arrangement(doc):
	"""(arrangement, {design: layout}) of a Combination design; checks every unit."""
	if not doc.get("parts"):
		frappe.throw(_("Add the units of this combination"))
	layouts, parts = {}, []
	for row in doc.parts:
		if row.part_design == doc.name:
			frappe.throw(_("Units row {0}: a combination cannot contain itself").format(row.idx))
		unit = frappe.get_doc("Product Design", row.part_design)
		if is_combo(unit):
			frappe.throw(_("Units row {0}: {1} is itself a combination. Use single designs.").format(row.idx, unit.name))
		if unit.status != "Approved":
			frappe.throw(_("Units row {0}: {1} must be Approved first").format(row.idx, unit.name))
		if doc.material_type and unit.material_type != doc.material_type:
			frappe.throw(_("Units row {0}: {1} is a {2} design, this combination is {3}").format(row.idx, unit.name, unit.material_type, doc.material_type))
		layouts[unit.name] = compute_layout(unit)
		parts.append({"design": unit.name, "width": flt(unit.width), "height": flt(unit.height), "repeat": row.repeat or 1})
		row.part_width, row.part_height = unit.width, unit.height
	try:
		arrangement = product_combo.arrange(parts, doc.combination_direction or "Horizontal", flt(doc.coupler_width_mm) / 10.0)
	except product_combo.ComboError as e:
		frappe.throw(str(e))
	return arrangement, layouts


def resolve_combo(doc):
	"""Size and classification of a combination come from its units."""
	arrangement, layouts = combo_arrangement(doc)
	first = frappe.get_doc("Product Design", doc.parts[0].part_design)
	doc.width, doc.height = arrangement["width"], arrangement["height"]
	for f in ("material_type", "profile_system", "product_category"):
		if not doc.get(f):
			doc.set(f, first.get(f))
	return product_combo.merge_layouts(arrangement, layouts)


def area_cm2(doc):
	"""Real outline area of ONE unit in cm2 (shaped frames are smaller than their bounding box); combinations add their units."""
	if is_combo(doc):
		return sum(area_cm2(frappe.get_doc("Product Design", r.part_design)) * (r.repeat or 1) for r in doc.parts)
	return flt(compute_layout(doc).get("outline_area_cm2")) or flt(doc.width) * flt(doc.height)


def panel_openings(doc):
	"""Opening type of every panel of ONE unit of the design (units of a combination included)."""
	if is_combo(doc):
		out = []
		for row in doc.parts:
			unit = frappe.get_doc("Product Design", row.part_design)
			out += panel_openings(unit) * (row.repeat or 1)
		return out
	return [p.get("opening_type") for p in compute_layout(doc)["panels"]]


def compute_layout(doc):
	if is_combo(doc):
		return resolve_combo(doc)
	frame, mullion = profile_widths_cm(doc.profile_system)
	if doc.get("frame_shape") == "Round":              # one panel in a ring frame: the column / panel tables are not used
		try:
			layout = product_geometry.build_layout(doc.width, doc.height, frame, mullion, [], shape=shape_for(doc))
		except product_geometry.LayoutError as e:
			frappe.throw(_("Layout error: {0}").format(str(e)))
		_fill_defaults(layout, doc, _movable())
		return layout
	normalise(doc)
	cols, errs = product_tree.build_columns([{"column_no": c.column_no, "width": c.width} for c in doc.columns],
		[_row(c, CELL_KEYS) for c in doc.cells], [_row(r, SUB_KEYS) for r in doc.get("subpanels") or []])
	if errs:
		frappe.throw("<br>".join(errs), title=_("Sub panels"))
	try:
		layout = product_geometry.build_layout(doc.width, doc.height, frame, mullion, cols, shape=shape_for(doc))
	except product_geometry.LayoutError as e:
		frappe.throw(_("Layout error: {0}").format(str(e)))
	_fill_defaults(layout, doc, _movable())
	return layout


def resolve(doc):
	"""Compute the layout and write the resolved panel sizes back to the read-only fields."""
	layout = compute_layout(doc)
	if is_combo(doc):
		return layout
	for col, lc in zip(doc.columns, layout["columns"]):
		col.panel_width = lc["width"]
	by_ref = {p["ref"]: p for p in layout["panels"]}
	for c in doc.cells:
		p = by_ref.get("C{0}R{1}".format(c.column_no, c.row_no))
		if p:
			c.panel_width, c.panel_height = p["width"], p["height"]
		else:                                    # a split cell has no panel of its own: show the area it covers
			kids = [q for r, q in by_ref.items() if r.startswith("C{0}R{1}.".format(c.column_no, c.row_no))]
			c.panel_width = c.panel_height = 0
			if kids:
				c.panel_width = round(max(q["x"] + q["width"] for q in kids) - min(q["x"] for q in kids), 2)
				c.panel_height = round(max(q["y"] + q["height"] for q in kids) - min(q["y"] for q in kids), 2)
	for r in doc.get("subpanels") or []:
		p = by_ref.get("C{0}R{1}.{2}".format(r.cell_column, r.cell_row, r.path))
		r.panel_width, r.panel_height = (p["width"], p["height"]) if p else (0, 0)
	return layout


def frame_fill(doc):
	"""The design's colour as a CSS colour when its Colour record has a hex code (#rgb / #rrggbb), else None."""
	import re
	code = frappe.db.get_value("Colour", doc.colour, "colour_code") if doc.get("colour") else None
	return code if code and re.fullmatch(r"#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})", code.strip()) else None


def svg_for(doc):
	layout = compute_layout(doc)
	return product_drawing.render_svg(layout, opening_symbols(), title=doc.design_title or doc.name, code=doc.name, revision=doc.revision or 1, frame_fill=frame_fill(doc))


def product_design_svg(design):
	"""Jinja helper for print formats: accepts a Product Design doc or name."""
	doc = frappe.get_doc("Product Design", design) if isinstance(design, str) else design
	return svg_for(doc)


def geometry_signature(doc):
	return (flt(doc.width), flt(doc.height), doc.profile_system, doc.material_type,
		tuple((c.column_no, flt(c.width)) for c in doc.columns),
		tuple((c.column_no, c.row_no, flt(c.height), c.opening_type, c.direction or "", c.glass_type or "", c.get("split") or "", c.get("hardware_set") or "",
			c.get("handle_item") or "", c.get("handle_position") or "", c.get("lock_item") or "") for c in doc.cells),
		tuple((r.cell_column, r.cell_row, r.path, flt(r.size), r.get("split") or "", r.opening_type or "", r.direction or "", r.glass_type or "", r.get("hardware_set") or "",
			r.get("handle_item") or "", r.get("handle_position") or "", r.get("lock_item") or "") for r in doc.get("subpanels") or []),
		doc.get("colour") or "", doc.get("default_glass_type") or "", doc.get("default_handle_item") or "", doc.get("default_lock_item") or "",
		doc.get("frame_shape") or "Rectangle", flt(doc.get("arch_rise")), doc.get("arch_opening_type") or "", doc.get("arch_glass_type") or "",
		doc.get("design_kind") or "Single", doc.get("combination_direction") or "", doc.get("coupler_profile") or "", flt(doc.get("coupler_width_mm")),
		tuple((r.part_design, r.repeat) for r in doc.get("parts") or []))


@frappe.whitelist()
def drawing_svg(design):
	"""SVG drawing of a Product Design, for thumbnails and hover previews on the Estimate Works grid."""
	frappe.has_permission("Product Design", "read", doc=design, throw=True)
	return svg_for(frappe.get_doc("Product Design", design))


def opening_problems(doc):
	"""Opening Type rules (size limits, required direction, category) checked against the resolved panels."""
	from construction_boq.utils import opening_rules
	if is_combo(doc):
		return []                          # every unit was checked when it was approved
	layout = compute_layout(doc)
	names = {p["opening_type"] for p in layout["panels"] if p.get("opening_type")}
	if not names:
		return []
	rules = {r.name: r for r in frappe.get_all("Opening Type", filters={"name": ["in", list(names)]},
		fields=["name", "min_width_mm", "max_width_mm", "min_height_mm", "max_height_mm", "requires_direction", "product_category"])}
	panels = [{"ref": p["ref"], "width": p["width"], "height": p["height"], "opening_type": p.get("opening_type"), "direction": p.get("direction")}
		for p in layout["panels"]]
	return opening_rules.check_panels(panels, rules, doc.product_category)


# ---- drawing editor: row edits (see product_edit) --------------------------------------------------------------

def _plain(doc):
	cols = [{"column_no": c.column_no, "width": c.width} for c in doc.columns]
	cells = [_row(c, CELL_KEYS) for c in doc.cells]
	subs = [_row(r, SUB_KEYS) for r in doc.get("subpanels") or []]
	return cols, cells, subs


def write_back(doc, cols, cells, subs):
	for row, new in zip(doc.columns, cols):
		row.width = new.get("width") or 0
	for row in doc.cells:
		new = next(x for x in cells if x["column_no"] == row.column_no and x["row_no"] == row.row_no)
		for k in CELL_KEYS:
			if k in new and k not in ("column_no", "row_no"):
				row.set(k, new[k] or (0 if k == "height" else None))
	doc.set("subpanels", [dict({k: (r.get(k) or (0 if k == "size" else None)) for k in SUB_KEYS}) for r in subs])
	for i, r in enumerate(doc.subpanels, 1):
		r.idx = i


def edit_design(doc, fn):
	"""Apply a product_edit function (plain rows in, plain rows out) to a Draft design; returns the new drawing SVG."""
	if doc.status != "Draft":
		frappe.throw(_("Only a Draft design can be edited. Create a new revision of an Approved one."))
	doc.check_permission("write")
	try:
		cols, cells, subs = fn(*_plain(doc))
	except (product_edit.EditError, product_geometry.LayoutError) as e:
		frappe.throw(str(e))
	write_back(doc, cols, cells, subs)
	resolve(doc)
	return svg_for(doc)


def move_divider(doc, divider, delta, minimum=5.0):
	layout = compute_layout(doc)

	def fn(cols, cells, subs):
		plan = product_geometry.plan_move(layout, divider, flt(delta), minimum)
		return product_edit.apply_plan(cols, cells, subs, plan)
	return edit_design(doc, fn)
