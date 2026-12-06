"""Production integration: standard thinkNXG ERP BOM / Work Order / Job Card extended with window & door data."""
import frappe
from frappe import _
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.utils import cint, flt, getdate, nowdate

from construction_boq.utils import bom_builder, engineering, instructions

STAGES = [  # (operation, shop-floor instruction attached to its Job Card)
	("Profile Cutting", "Cutting List"), ("Punching", None), ("Milling", None), ("Drilling", None), ("Routing", None),
	("Corner Crimping", None), ("Welding", None), ("Corner Cleaning", None), ("Reinforcement Installation", None),
	("Hardware Installation", "Hardware List"), ("Glass Installation", "Glass List"), ("Glazing", "Glass List"), ("Assembly", None),
	("Quality Inspection", None), ("Packing", None), ("Dispatch", None),
]


def setup():
	"""after_migrate: custom fields on standard thinkNXG ERP documents (idempotent)."""
	create_custom_fields({
		"BOM": [
			{"fieldname": "product_design", "label": "Product Design", "fieldtype": "Link", "options": "Product Design", "insert_after": "item", "read_only": 1, "no_copy": 1},
			{"fieldname": "design_revision", "label": "Design Revision", "fieldtype": "Int", "insert_after": "product_design", "read_only": 1, "no_copy": 1},
		],
		"Work Order": [
			{"fieldname": "product_design", "label": "Product Design", "fieldtype": "Link", "options": "Product Design", "insert_after": "bom_no",
				"fetch_from": "bom_no.product_design", "read_only": 1, "no_copy": 1},
		],
		"Job Card": [
			{"fieldname": "product_design", "label": "Product Design", "fieldtype": "Link", "options": "Product Design", "insert_after": "work_order",
				"fetch_from": "work_order.product_design", "read_only": 1},
			{"fieldname": "cutting_instructions", "label": "Fabrication Instructions", "fieldtype": "Long Text", "insert_after": "product_design"},
		],
		"Operation": [
			{"fieldname": "instruction_type", "label": "Job Card Instruction", "fieldtype": "Select", "options": "\nCutting List\nGlass List\nHardware List", "insert_after": "workstation"},
		],
	}, update=True)


# ------------------------------------------------------------------ routes and BOM
def pick_route(material_type, product_category=None):
	"""A route for the material; a category-specific route beats a generic one."""
	for cat in ([product_category] if product_category else []) + [None]:
		filters = {"material_type": material_type, "disabled": 0, "product_category": cat if cat else ["in", ["", None]]}
		r = frappe.get_all("Fabrication Route", filters=filters, pluck="name", limit=1)
		if r:
			return frappe.get_doc("Fabrication Route", r[0])
	return None


def _stock_info(items):
	items = [i for i in set(items) if i]
	return {r.name: r.stock_uom for r in frappe.get_all("Item", filters={"name": ["in", items or [""]]}, fields=["name", "stock_uom"])}


def make_bom(product_design, item=None, company=None):
	"""Draft BOM for ONE unit of `item` (default: the design's Default Finished Item), from the engineering output of an approved Product Design."""
	from construction_boq.utils.finished_item import resolve_item
	d = frappe.get_doc("Product Design", product_design)
	item = resolve_item(item, d.get("finished_item"))
	if not item:
		frappe.throw(_("Product Design {0} has no Default Finished Item; set one on the design or give the Item").format(d.name))
	if d.status != "Approved":
		frappe.throw(_("Product Design {0} must be Approved before production").format(d.name))
	existing = frappe.db.exists("BOM", {"item": item, "product_design": d.name, "docstatus": ["<", 2], "is_active": 1})
	if existing:
		return existing

	eng = engineering.with_consumption(engineering.design_engineering(d))
	profiles = {p.name: {"item": p.item, "stock_uom": None} for p in frappe.get_all("Profile", filters={"name": ["in", [c["profile"] for c in eng["cutting"]] or [""]]}, fields=["name", "item"])}
	glass = {g.name: {"item": g.item, "stock_uom": None, "wastage_percent": g.wastage_percent}
		for g in frappe.get_all("Glass Type", filters={"name": ["in", list(bom_builder.glass_type_names(eng)) or [""]]}, fields=["name", "item", "wastage_percent"])}
	uoms = _stock_info([v["item"] for v in profiles.values()] + [v["item"] for v in glass.values()] + [h["item_code"] for h in eng["hardware"]] + bom_builder.extra_items(eng))
	for v in list(profiles.values()) + list(glass.values()):
		v["stock_uom"] = uoms.get(v["item"])
	rows, problems = bom_builder.build_items(eng, profiles, glass, uoms, frappe.db.get_single_value("BOQ Settings", "bar_costing") or "Whole bars")
	if problems:
		frappe.throw(_("Cannot create the BOM for {0}:<br>{1}").format(d.name, "<br>".join(problems)), title=_("Engineering data incomplete"))
	if not rows:
		frappe.throw(_("The engineering output of {0} has no materials. Add cutting rules, glass types or hardware sets.").format(d.name))

	route = pick_route(d.material_type, d.product_category)
	ops = [{"operation": o.operation, "workstation": o.workstation, "time_in_mins": flt(o.time_in_mins)} for o in route.operations] if route else []
	if not route:
		frappe.msgprint(_("No Fabrication Route for {0}; the BOM is created without operations.").format(d.material_type), indicator="orange", alert=True)

	bom = frappe.get_doc({
		"doctype": "BOM", "item": item, "quantity": 1, "company": company or frappe.db.get_single_value("Global Defaults", "default_company"),
		"product_design": d.name, "design_revision": d.revision, "with_operations": 1 if ops else 0, "operations": ops,
		"items": [{"item_code": r["item_code"], "qty": r["qty"], "uom": r["uom"]} for r in rows],
	})
	bom.insert()
	return bom.name


@frappe.whitelist()
def make_bom_for_design(product_design, item=None):
	"""Create (or return) the draft BOM of a Product Design for its Default Finished Item."""
	frappe.has_permission("BOM", "create", throw=True)
	return make_bom(product_design, item)


@frappe.whitelist()
def make_boms_for_estimate(estimate):
	"""One draft BOM per Work linked to an Approved Product Design."""
	frappe.has_permission("Estimate", "read", estimate, throw=True)
	frappe.has_permission("BOM", "create", throw=True)
	est = frappe.get_doc("Estimate", estimate)
	out = []
	for w in est.works:
		if w.get("product_design"):
			out.append({"work_title": w.work_title, "bom": make_bom(w.product_design, w.work_title or None)})
	if not out:
		frappe.throw(_("No Work in this Estimate is linked to a Product Design"))
	return out


# ------------------------------------------------------------------ Job Card instructions
def job_card_fill(doc, method=None):
	"""Fill the operation's shop-floor instructions (cutting / glass / hardware list) for the card quantity."""
	if not doc.get("product_design") or doc.get("cutting_instructions"):
		return
	kind = frappe.db.get_value("Operation", doc.operation, "instruction_type")
	if not kind:
		return
	eng = engineering.design_engineering(doc.product_design)
	text = instructions.format_instructions(kind, eng, flt(doc.for_quantity) or 1)
	if text:
		doc.cutting_instructions = "{0} - {1} x {2}\n{3}".format(doc.operation, doc.product_design, flt(doc.for_quantity) or 1, text)


# ------------------------------------------------------------------ inspections
def pick_checklist(material_type):
	for mt in ([material_type] if material_type else []) + [None]:
		r = frappe.get_all("QC Checklist Template", filters={"disabled": 0, "material_type": mt if mt else ["in", ["", None]]}, pluck="name", limit=1)
		if r:
			return r[0]
	return None


@frappe.whitelist()
def make_inspection(job_card):
	frappe.has_permission("Job Card", "read", job_card, throw=True)
	jc = frappe.get_doc("Job Card", job_card)
	design = jc.get("product_design")
	mat = frappe.db.get_value("Product Design", design, "material_type") if design else None
	tpl = pick_checklist(mat)
	if not tpl:
		frappe.throw(_("Create a QC Checklist Template first"))
	ins = frappe.get_doc({"doctype": "Fabrication Inspection", "job_card": jc.name, "work_order": jc.work_order, "product_design": design,
		"template": tpl, "inspected_qty": flt(jc.for_quantity) or 1})
	ins.load_checklist()
	return ins.insert().name
