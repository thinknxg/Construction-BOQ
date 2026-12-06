"""Glass Cutting Plan: DB glue around glass_nesting (generate sheets for an Estimate or a Product Design)."""
import csv
import io
import json

import frappe
from frappe import _
from frappe.utils import cint, flt

from construction_boq.utils import engineering
from construction_boq.utils import glass_nesting as gn


def _panes(doc):
	"""Panes to cut: the component glass of every unit, cut to the glass size, times the units / work quantities."""
	if doc.estimate:
		return engineering.estimate_engineering(doc.estimate)["glazing"]["panes"]
	eng = engineering.design_engineering(doc.product_design)
	return engineering.glazing.scale(eng["glazing"], max(cint(doc.units), 1))["panes"]


def generate(doc):
	panes = _panes(doc)
	if not panes:
		frappe.throw(_("There is no glass to cut: the linked design(s) have no panels with a Glass Type"))
	if any(not p.get("glass_type") for p in panes):
		frappe.throw(_("Some panels have no Glass Type: choose one on the Product Design so they can be nested"))
	names = sorted({p["glass_type"] for p in panes})
	types = {g.name: g for g in frappe.get_all("Glass Type", filters={"name": ["in", names]}, fields=["name", "sheet_width_mm", "sheet_height_mm", "can_rotate"])}
	missing = [n for n in names if not (flt(types[n].sheet_width_mm) and flt(types[n].sheet_height_mm))]
	if missing:
		frappe.throw(_("Set the stock Sheet Width and Height on Glass Type: {0}").format(", ".join(missing)))
	if not doc.company:
		doc.company = frappe.defaults.get_user_default("Company") or frappe.db.get_single_value("Global Defaults", "default_company")
	doc.set("sheets", [])
	totals = {"sheets": 0, "pane_area_m2": 0.0, "sheet_area_m2": 0.0, "pieces": 0, "lower": 0}
	approx = False
	for name in names:
		gt = types[name]
		rows = [{"width_mm": p["width_mm"], "height_mm": p["height_mm"], "qty": p["qty"], "label": "{0}x{1}".format("{:g}".format(p["width_mm"]), "{:g}".format(p["height_mm"])),
			"glass_type": name, "rotate": bool(gt.can_rotate)} for p in panes if p["glass_type"] == name]
		approx = approx or any(p.get("approx") for p in panes if p["glass_type"] == name)
		try:
			pieces = gn.expand(rows)
			res = gn.nest(pieces, flt(gt.sheet_width_mm), flt(gt.sheet_height_mm), trim=flt(doc.trim_mm), gap=flt(doc.gap_mm), allow_rotate=bool(doc.allow_rotate))
		except gn.NestingError as e:
			frappe.throw(_("{0}: {1}").format(name, str(e)))
		for s in res["sheets"]:
			counts = {}
			for p in s["placements"]:
				k = "{:g} x {:g}".format(p["w"], p["h"])
				counts[k] = counts.get(k, 0) + 1
			doc.append("sheets", {"glass_type": name, "sheet_no": s["sheet_no"], "sheet_width_mm": s["width_mm"], "sheet_height_mm": s["height_mm"],
				"pieces_text": "; ".join("{0} x {1}".format(n, k) for k, n in counts.items()), "used_area_m2": s["used_area_m2"],
				"utilisation_percent": s["utilisation_percent"], "largest_offcut": "{:g} x {:g}".format(*s["largest_offcut_mm"]),
				"placements_json": json.dumps(s["placements"])})
		sm = res["summary"]
		totals["sheets"] += sm["sheets"]
		totals["pane_area_m2"] += sm["pane_area_m2"]
		totals["sheet_area_m2"] += sm["sheet_area_m2"]
		totals["pieces"] += sm["pieces"]
		totals["lower"] += gn.lower_bound(pieces, flt(gt.sheet_width_mm), flt(gt.sheet_height_mm), flt(doc.trim_mm))
	doc.sheet_count, doc.pane_count, doc.lower_bound_sheets = totals["sheets"], totals["pieces"], totals["lower"]
	doc.utilisation_percent = round(totals["pane_area_m2"] / totals["sheet_area_m2"] * 100, 2) if totals["sheet_area_m2"] else 0
	doc.waste_m2 = round(totals["sheet_area_m2"] - totals["pane_area_m2"], 3)
	doc.note = _("Heuristic layout (guillotine cuts): not proven optimal.") + (" " + _("Curved or sloping glass is nested on its bounding rectangle.") if approx else "")


def sheet_images(doc):
	out = []
	for s in doc.sheets:
		sheet = {"width_mm": s.sheet_width_mm, "height_mm": s.sheet_height_mm, "placements": json.loads(s.placements_json or "[]")}
		out.append({"title": _("{0}: sheet {1} ({2}%)").format(s.glass_type, s.sheet_no, s.utilisation_percent), "svg": gn.svg(sheet)})
	return out


def export(doc):
	"""CSV of every pane position on every sheet (x, y from the sheet's top-left corner). Machine-specific glass formats need the machine's specification."""
	if not doc.sheets:
		frappe.throw(_("Generate the layout first"))
	frappe.has_permission("Glass Cutting Plan", "read", doc.name, throw=True)
	out = io.StringIO()
	w = csv.writer(out, lineterminator="\n")
	w.writerow(["glass_type", "sheet_no", "sheet_width_mm", "sheet_height_mm", "x_mm", "y_mm", "width_mm", "height_mm", "rotated"])
	for s in doc.sheets:
		for p in json.loads(s.placements_json or "[]"):
			w.writerow([s.glass_type, s.sheet_no, s.sheet_width_mm, s.sheet_height_mm, p["x"], p["y"], p["w"], p["h"], 1 if p.get("rotated") else 0])
	return {"filename": doc.name + "-glass.csv", "content": out.getvalue()}
