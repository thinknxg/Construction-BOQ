"""Cutting Plan: DB glue around cutting_optimizer (generate, release, cancel, export)."""
import json

import frappe
from frappe import _
from frappe.utils import cint, flt

from construction_boq.utils import cnc_export, cutting_optimizer as co, machine_format, stock_return
from construction_boq.utils import engineering


def _cut_rows(doc):
	if doc.estimate:
		return engineering.estimate_engineering(doc.estimate)["cutting"]
	eng = engineering.design_engineering(doc.product_design)
	return engineering.ec.scale(eng["cutting"], max(cint(doc.units), 1))


def _bar_text(bar):
	return "; ".join("{0:g} x {1}".format(l, n) for l, n in co.group_pieces(bar))


def generate(doc):
	"""Optimise every profile of the Estimate / Product Design and refill the bars table (a Draft plan only)."""
	if doc.status != "Draft":
		frappe.throw(_("Only a Draft plan can be generated"))
	rows = _cut_rows(doc)
	if not rows:
		frappe.throw(_("There is nothing to cut: no cutting rules matched the linked design(s)"))
	codes = sorted({r["profile"] for r in rows})
	profiles = {p.name: p for p in frappe.get_all("Profile", filters={"name": ["in", codes]}, fields=["name", "stock_length", "saw_kerf_mm", "cutting_allowance_mm"])}
	missing = [c for c in codes if not flt((profiles.get(c) or {}).get("stock_length"))]
	if missing:
		frappe.throw(_("Set a Stock Length on Profile: {0}").format(", ".join(missing)))
	if not doc.company:
		doc.company = frappe.defaults.get_user_default("Company") or frappe.db.get_single_value("Global Defaults", "default_company")
	doc.set("bars", [])
	totals = {"stock_bars": 0, "remnant_bars": 0, "piece_mm": 0.0, "bar_mm": 0.0, "reusable_mm": 0.0, "scrap_mm": 0.0, "lower_bound_bars": 0}
	unproven, all_proven = [], True
	for code in codes:
		p = profiles[code]
		rem = []
		if doc.use_remnants:
			rem = [r for r in frappe.get_all("Profile Remnant", filters={"profile": code, "status": "Available"}, fields=["name", "length_mm", "company"], order_by="length_mm asc")
				if not r.company or r.company == doc.company]  # a blank company means shared
		try:
			res = co.optimise(co.expand([r for r in rows if r["profile"] == code]), flt(p.stock_length) * 1000, kerf=flt(p.saw_kerf_mm),
				allowance=flt(p.cutting_allowance_mm), end_trim=flt(doc.end_trim_mm), remnants=[r.length_mm for r in rem], min_remnant_mm=flt(doc.min_remnant_mm),
				exact=bool(cint(doc.exact_search)))
		except co.CuttingError as e:
			frappe.throw(_("{0}: {1}").format(code, str(e)))
		pool = list(rem)
		for b in res["bars"]:
			rname = None
			if b["source"] == "Remnant":  # match the optimiser's anonymous remnant length back to a record
				for r in pool:
					if abs(r.length_mm - b["length_mm"]) < 1e-6:
						rname = r.name
						pool.remove(r)
						break
			doc.append("bars", {"profile": code, "bar_no": b["bar_no"], "source": b["source"], "remnant": rname, "length_mm": b["length_mm"],
				"pieces_text": _bar_text(b), "used_mm": b["used_mm"], "offcut_mm": b["offcut_mm"], "reusable": 1 if b["reusable"] else 0,
				"pieces_json": json.dumps(b["pieces"], default=str)})
		s = res["summary"]
		for k in totals:
			totals[k] += s[k]
		if not s["proven_optimal"]:
			all_proven = False
			unproven.append(_("{0}: {1} new bars, at least {2} needed").format(code, s["stock_bars"], s["lower_bound_bars"]))
	doc.stock_bars, doc.remnant_bars = totals["stock_bars"], totals["remnant_bars"]
	doc.utilisation_percent = round(totals["piece_mm"] / totals["bar_mm"] * 100, 2) if totals["bar_mm"] else 0
	doc.lower_bound_bars, doc.proven_optimal = totals["lower_bound_bars"], 1 if all_proven else 0
	doc.optimality_note = (_("The number of new bars is the proven minimum for every profile.") if all_proven else
		_("Heuristic result, not proven optimal ({0}). Offcuts are not optimised in either case.").format("; ".join(unproven)))
	doc.reusable_m, doc.scrap_m = round(totals["reusable_mm"] / 1000, 3), round(totals["scrap_mm"] / 1000, 3)


def release(doc):
	"""Consume the remnants the plan uses and register its reusable offcuts as new remnants."""
	if doc.status != "Draft" or not doc.bars:
		frappe.throw(_("Generate the plan first; only a Draft plan can be released"))
	used = [b.remnant for b in doc.bars if b.remnant]
	for name in used:
		if frappe.db.get_value("Profile Remnant", name, "status") != "Available":
			frappe.throw(_("Remnant {0} is no longer available. Generate the plan again.").format(name))
	for name in used:
		frappe.db.set_value("Profile Remnant", name, {"status": "Used", "used_in_plan": doc.name})
	for b in doc.bars:
		if b.reusable:
			r = frappe.get_doc({"doctype": "Profile Remnant", "profile": b.profile, "length_mm": b.offcut_mm, "source_plan": doc.name, "company": doc.company}).insert()
			b.new_remnant = r.name
	doc.status = "Released"
	doc.save()
	if stock_return.enabled():
		rows, problems = stock_return.profile_rows(doc)
		stock_return.post(doc, rows, problems)


def cancel(doc):
	if doc.status != "Released":
		frappe.throw(_("Only a Released plan can be cancelled"))
	stock_return.undo(doc)
	made = [b.new_remnant for b in doc.bars if b.new_remnant]
	for name in made:
		if frappe.db.exists("Profile Remnant", name) and frappe.db.get_value("Profile Remnant", name, "status") != "Available":
			frappe.throw(_("Remnant {0} created by this plan has already been used; cancel the plan that used it first").format(name))
	for name in made:
		frappe.delete_doc("Profile Remnant", name, force=1)
	for r in frappe.get_all("Profile Remnant", filters={"used_in_plan": doc.name}, pluck="name"):
		frappe.db.set_value("Profile Remnant", r, {"status": "Available", "used_in_plan": None})
	for b in doc.bars:
		b.new_remnant = None
	doc.status = "Cancelled"
	doc.save()


def plans_for_export(doc):
	by = {}
	for b in doc.bars:
		by.setdefault(b.profile, []).append({"bar_no": b.bar_no, "source": b.source, "length_mm": b.length_mm, "offcut_mm": b.offcut_mm,
			"pieces": json.loads(b.pieces_json or "[]")})
	return [{"plan": doc.name, "profile": p, "bars": bars} for p, bars in sorted(by.items())]


def export(doc, fmt):
	if not doc.bars:
		frappe.throw(_("Generate the plan first"))
	frappe.has_permission("Cutting Plan", "read", doc.name, throw=True)
	custom = _custom_format(fmt)
	if custom:
		try:
			text = machine_format.render(custom, plans_for_export(doc), today=frappe.utils.nowdate())
		except machine_format.FormatError as e:
			frappe.throw(str(e))
		return {"filename": "{0}.{1}".format(doc.name, custom["extension"]), "content": text}
	try:
		text = cnc_export.export(fmt, plans_for_export(doc))
	except ValueError as e:
		frappe.throw(str(e))
	return {"filename": "{0}-{1}.{2}".format(doc.name, fmt.split()[0].lower(), "json" if fmt == "JSON" else "txt" if "text" in fmt else "csv"), "content": text}


def _custom_format(name):
	if name in cnc_export.ADAPTERS or not frappe.db.exists("Machine Format", {"name": name, "disabled": 0, "applies_to": "Profile Cutting Plan"}):
		return None
	d = frappe.get_doc("Machine Format", name)
	return {k: d.get(k) for k in machine_format.SECTIONS + ("line_ending", "decimal_separator", "extension")}


@frappe.whitelist()
def export_formats():
	"""Built-in formats plus the Machine Formats the company has defined."""
	return sorted(cnc_export.ADAPTERS) + sorted(frappe.get_all("Machine Format", filters={"disabled": 0, "applies_to": "Profile Cutting Plan"}, pluck="name"))
