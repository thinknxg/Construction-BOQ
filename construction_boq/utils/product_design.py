"""Product Design services that need the database (geometry itself is pure: product_geometry / product_drawing)."""
import frappe
from frappe import _
from frappe.utils import flt

from construction_boq.utils import product_drawing, product_geometry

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


def compute_layout(doc):
	normalise(doc)
	frame, mullion = profile_widths_cm(doc.profile_system)
	columns = []
	for col in doc.columns:
		cells = [{"height": flt(c.height) or None, "opening_type": c.opening_type, "direction": c.direction, "glass_type": c.glass_type}
			for c in doc.cells if c.column_no == col.column_no]
		columns.append({"width": flt(col.width) or None, "cells": cells})
	try:
		return product_geometry.build_layout(doc.width, doc.height, frame, mullion, columns)
	except product_geometry.LayoutError as e:
		frappe.throw(_("Layout error: {0}").format(str(e)))


def resolve(doc):
	"""Compute the layout and write the resolved panel sizes back to the read-only fields."""
	layout = compute_layout(doc)
	for col, lc in zip(doc.columns, layout["columns"]):
		col.panel_width = lc["width"]
	by_pos = {(p["column_no"], p["row_no"]): p for p in layout["panels"]}
	for c in doc.cells:
		p = by_pos[(c.column_no, c.row_no)]
		c.panel_width, c.panel_height = p["width"], p["height"]
	return layout


def svg_for(doc):
	layout = compute_layout(doc)
	return product_drawing.render_svg(layout, opening_symbols(), title=doc.design_title or doc.name, code=doc.name, revision=doc.revision or 1)


def product_design_svg(design):
	"""Jinja helper for print formats: accepts a Product Design doc or name."""
	doc = frappe.get_doc("Product Design", design) if isinstance(design, str) else design
	return svg_for(doc)


def geometry_signature(doc):
	return (flt(doc.width), flt(doc.height), doc.profile_system, doc.material_type,
		tuple((c.column_no, flt(c.width)) for c in doc.columns),
		tuple((c.column_no, c.row_no, flt(c.height), c.opening_type, c.direction or "", c.glass_type or "") for c in doc.cells))


@frappe.whitelist()
def drawing_svg(design):
	"""SVG drawing of a Product Design, for thumbnails and hover previews on the Estimate Works grid."""
	frappe.has_permission("Product Design", "read", doc=design, throw=True)
	return svg_for(frappe.get_doc("Product Design", design))


def opening_problems(doc):
	"""Opening Type rules (size limits, required direction, category) checked against the resolved panels."""
	from construction_boq.utils import opening_rules
	names = {c.opening_type for c in doc.cells if c.opening_type}
	if not names:
		return []
	rules = {r.name: r for r in frappe.get_all("Opening Type", filters={"name": ["in", list(names)]},
		fields=["name", "min_width_mm", "max_width_mm", "min_height_mm", "max_height_mm", "requires_direction", "product_category"])}
	panels = [{"column_no": c.column_no, "row_no": c.row_no, "width": c.panel_width, "height": c.panel_height,
		"opening_type": c.opening_type, "direction": c.direction} for c in doc.cells]
	return opening_rules.check_panels(panels, rules, doc.product_category)
