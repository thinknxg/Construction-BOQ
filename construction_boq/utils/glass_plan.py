"""Glass Cutting Plan: DB glue around glass_nesting (generate sheets for an Estimate or a Product Design)."""
import csv
import io
import json

import frappe
from frappe import _
from frappe.utils import cint, flt

from construction_boq.utils import engineering
from construction_boq.utils import glass_nesting as gn
from construction_boq.utils import machine_format, stock_return


def _panes(doc):
	"""Panes to cut: the component glass of every unit, cut to the glass size, times the units / work quantities."""
	if doc.estimate:
		return engineering.estimate_engineering(doc.estimate)["glazing"]["panes"]
	eng = engineering.design_engineering(doc.product_design)
	return engineering.glazing.scale(eng["glazing"], max(cint(doc.units), 1))["panes"]


def generate(doc):
	if doc.status != "Draft":
		frappe.throw(_("Only a Draft plan can be generated"))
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
	totals = {"stock": 0, "remnant": 0, "pane_area_m2": 0.0, "sheet_area_m2": 0.0, "pieces": 0, "lower": 0}
	approx = False
	minimum = flt(doc.min_remnant_mm)
	for name in names:
		gt = types[name]
		rows = [{"width_mm": p["width_mm"], "height_mm": p["height_mm"], "qty": p["qty"], "label": "{0}x{1}".format("{:g}".format(p["width_mm"]), "{:g}".format(p["height_mm"])),
			"glass_type": name, "rotate": bool(gt.can_rotate)} for p in panes if p["glass_type"] == name]
		approx = approx or any(p.get("approx") for p in panes if p["glass_type"] == name)
		rem = []
		if doc.use_remnants:
			rem = [(r.width_mm, r.height_mm, r.name) for r in frappe.get_all("Glass Remnant", filters={"glass_type": name, "status": "Available"},
				fields=["name", "width_mm", "height_mm", "company"]) if not r.company or r.company == doc.company]
		try:
			pieces = gn.expand(rows)
			res = gn.nest_with_remnants(pieces, flt(gt.sheet_width_mm), flt(gt.sheet_height_mm), rem, trim=flt(doc.trim_mm), gap=flt(doc.gap_mm), allow_rotate=bool(doc.allow_rotate))
		except gn.NestingError as e:
			frappe.throw(_("{0}: {1}").format(name, str(e)))
		for s in res["sheets"]:
			counts = {}
			for p in s["placements"]:
				k = "{:g} x {:g}".format(p["w"], p["h"])
				counts[k] = counts.get(k, 0) + 1
			ow, oh = s["largest_offcut_mm"]
			doc.append("sheets", {"glass_type": name, "sheet_no": s["sheet_no"], "source": s["source"], "remnant": s.get("remnant"), "sheet_width_mm": s["width_mm"],
				"sheet_height_mm": s["height_mm"], "pieces_text": "; ".join("{0} x {1}".format(n, k) for k, n in counts.items()), "used_area_m2": s["used_area_m2"],
				"utilisation_percent": s["utilisation_percent"], "largest_offcut": "{:g} x {:g}".format(ow, oh), "offcut_w": ow, "offcut_h": oh,
				"reusable": 1 if min(ow, oh) >= minimum > 0 else 0, "placements_json": json.dumps(s["placements"])})
		sm = res["summary"]
		totals["stock"] += sm["stock_sheets"]
		totals["remnant"] += sm["remnant_sheets"]
		totals["pane_area_m2"] += sm["pane_area_m2"]
		totals["sheet_area_m2"] += sm["sheet_area_m2"]
		totals["pieces"] += sm["pieces"]
		totals["lower"] += gn.lower_bound(pieces, flt(gt.sheet_width_mm), flt(gt.sheet_height_mm), flt(doc.trim_mm))
	doc.sheet_count, doc.remnant_sheets, doc.pane_count, doc.lower_bound_sheets = totals["stock"], totals["remnant"], totals["pieces"], totals["lower"]
	doc.utilisation_percent = round(totals["pane_area_m2"] / totals["sheet_area_m2"] * 100, 2) if totals["sheet_area_m2"] else 0
	doc.waste_m2 = round(totals["sheet_area_m2"] - totals["pane_area_m2"], 3)
	doc.note = _("Heuristic layout (guillotine cuts): not proven optimal.") + (" " + _("Curved or sloping glass is nested on its bounding rectangle.") if approx else "")


def release(doc):
	"""Consume the remnants the plan uses and register its reusable offcuts as new Glass Remnants (optionally drafting a Stock Entry)."""
	if doc.status != "Draft" or not doc.sheets:
		frappe.throw(_("Generate the layout first; only a Draft plan can be released"))
	used = [s.remnant for s in doc.sheets if s.remnant]
	for name in used:
		if frappe.db.get_value("Glass Remnant", name, "status") != "Available":
			frappe.throw(_("Remnant {0} is no longer available. Generate the plan again.").format(name))
	for name in used:
		frappe.db.set_value("Glass Remnant", name, {"status": "Used", "used_in_plan": doc.name})
	for s in doc.sheets:
		if s.reusable:
			r = frappe.get_doc({"doctype": "Glass Remnant", "glass_type": s.glass_type, "width_mm": s.offcut_w, "height_mm": s.offcut_h, "source_plan": doc.name, "company": doc.company}).insert()
			s.new_remnant = r.name
	doc.status = "Released"
	doc.save()
	if stock_return.enabled():
		rows, problems = stock_return.glass_rows(doc)
		stock_return.post(doc, rows, problems)


def cancel(doc):
	if doc.status != "Released":
		frappe.throw(_("Only a Released plan can be cancelled"))
	stock_return.undo(doc)
	made = [s.new_remnant for s in doc.sheets if s.new_remnant]
	for name in made:
		if frappe.db.exists("Glass Remnant", name) and frappe.db.get_value("Glass Remnant", name, "status") != "Available":
			frappe.throw(_("Remnant {0} created by this plan has already been used; cancel the plan that used it first").format(name))
	for name in made:
		frappe.delete_doc("Glass Remnant", name, force=1)
	for r in frappe.get_all("Glass Remnant", filters={"used_in_plan": doc.name}, pluck="name"):
		frappe.db.set_value("Glass Remnant", r, {"status": "Available", "used_in_plan": None})
	for s in doc.sheets:
		s.new_remnant = None
	doc.status = "Cancelled"
	doc.save()


def sheet_images(doc):
	out = []
	for s in doc.sheets:
		sheet = {"width_mm": s.sheet_width_mm, "height_mm": s.sheet_height_mm, "placements": json.loads(s.placements_json or "[]")}
		out.append({"title": _("{0}: sheet {1} ({2}%)").format(s.glass_type, s.sheet_no, s.utilisation_percent), "svg": gn.svg(sheet)})
	return out


def export_formats():
	"""Built-in CSV plus the Machine Formats made for glass plans."""
	return ["Generic CSV"] + sorted(frappe.get_all("Machine Format", filters={"disabled": 0, "applies_to": "Glass Cutting Plan"}, pluck="name"))


def export(doc, fmt="Generic CSV"):
	"""CSV of every pane position on every sheet (x, y from the sheet's top-left corner), or a user-defined Machine Format for glass."""
	if not doc.sheets:
		frappe.throw(_("Generate the layout first"))
	frappe.has_permission("Glass Cutting Plan", "read", doc.name, throw=True)
	if fmt != "Generic CSV":
		if not frappe.db.exists("Machine Format", {"name": fmt, "disabled": 0, "applies_to": "Glass Cutting Plan"}):
			frappe.throw(_("Unknown glass export format {0}").format(fmt))
		mf = frappe.get_doc("Machine Format", fmt)
		sheets = [{"glass_type": s.glass_type, "sheet_no": s.sheet_no, "source": s.source, "width_mm": s.sheet_width_mm, "height_mm": s.sheet_height_mm,
			"utilisation_percent": s.utilisation_percent, "placements": json.loads(s.placements_json or "[]")} for s in doc.sheets]
		try:
			text = machine_format.render_glass({k: mf.get(k) for k in machine_format.GLASS_SECTIONS + ("line_ending", "decimal_separator")}, doc.name, sheets, today=frappe.utils.nowdate())
		except machine_format.FormatError as e:
			frappe.throw(str(e))
		return {"filename": "{0}.{1}".format(doc.name, mf.extension), "content": text}
	out = io.StringIO()
	w = csv.writer(out, lineterminator="\n")
	w.writerow(["glass_type", "sheet_no", "sheet_width_mm", "sheet_height_mm", "x_mm", "y_mm", "width_mm", "height_mm", "rotated"])
	for s in doc.sheets:
		for p in json.loads(s.placements_json or "[]"):
			w.writerow([s.glass_type, s.sheet_no, s.sheet_width_mm, s.sheet_height_mm, p["x"], p["y"], p["w"], p["h"], 1 if p.get("rotated") else 0])
	return {"filename": doc.name + "-glass.csv", "content": out.getvalue()}
