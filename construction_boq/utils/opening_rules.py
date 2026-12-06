"""Opening Type rules checked against a Product Design's panels (pure; no database).

An Opening Type can carry: size limits (mm, 0 = no limit), "requires direction" (hinge side / travel direction must be
chosen for every panel of that type) and a Product Category it is meant for. Fixed glazing normally has none of these.
"""


def check_panels(panels, rules, product_category=None):
	"""panels: [{"column_no","row_no","width","height","opening_type","direction"}] with width/height in cm.
	rules: {opening_type: {"min_width_mm","max_width_mm","min_height_mm","max_height_mm","requires_direction","product_category"}}
	Returns a list of readable problems (empty when everything fits)."""
	out = []
	for p in panels:
		r = rules.get(p.get("opening_type"))
		if not r:
			continue
		ref = "{0} ({1})".format(p.get("ref") or "C{0}R{1}".format(p.get("column_no"), p.get("row_no")), p.get("opening_type"))
		w, h = (p.get("width") or 0) * 10, (p.get("height") or 0) * 10
		for label, val, lo, hi in (("width", w, r.get("min_width_mm"), r.get("max_width_mm")), ("height", h, r.get("min_height_mm"), r.get("max_height_mm"))):
			if lo and val < lo:
				out.append("{0}: {1} {2:g} mm is below the minimum {3:g} mm".format(ref, label, val, lo))
			if hi and val > hi:
				out.append("{0}: {1} {2:g} mm is above the maximum {3:g} mm".format(ref, label, val, hi))
		if r.get("requires_direction") and not p.get("direction"):
			out.append("{0}: choose a direction (hinge side / travel direction)".format(ref))
		cat = r.get("product_category")
		if cat and product_category and cat != product_category:
			out.append("{0}: this opening type is meant for {1}, not {2}".format(ref, cat, product_category))
	return out


def validate_limits(r):
	"""Opening Type document values -> list of problems with the definition itself."""
	out = []
	for k in ("min_width_mm", "max_width_mm", "min_height_mm", "max_height_mm"):
		if (r.get(k) or 0) < 0:
			out.append("{0} cannot be negative".format(k))
	for d in ("width", "height"):
		lo, hi = r.get("min_%s_mm" % d) or 0, r.get("max_%s_mm" % d) or 0
		if lo and hi and lo > hi:
			out.append("Minimum {0} is greater than the maximum".format(d))
	return out
