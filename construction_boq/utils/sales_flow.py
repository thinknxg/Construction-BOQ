"""Sales -> production -> dispatch -> installation glue on standard thinkNXG ERP documents."""
import frappe
from frappe import _
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.utils import flt, getdate

from construction_boq.utils import dispatch_rules

INSTALL_CHECKS = ["Frame level and plumb", "Fixing and anchoring complete", "Sealant and gaskets complete", "Hardware operation smooth",
	"Glass clean and undamaged", "Drainage and weep holes clear", "Site cleaned"]


def setup():
	"""after_migrate (idempotent). Quotation Item -> Sales Order Item copy by matching fieldname."""
	f = {"fieldname": "product_design", "label": "Product Design", "fieldtype": "Link", "options": "Product Design", "insert_after": "item_name", "no_copy": 0}
	fields = {"Quotation Item": [f], "Sales Order Item": [f], "Delivery Note Item": [f]}
	if frappe.db.exists("DocType", "Installation Note"):
		fields["Installation Note"] = [
			{"fieldname": "installation_checks", "label": "Installation Checks", "fieldtype": "Table", "options": "Installation Check", "insert_after": "items"},
			{"fieldname": "customer_signoff_by", "label": "Customer Sign-off (Name)", "fieldtype": "Data", "insert_after": "installation_checks"},
			{"fieldname": "customer_signoff_date", "label": "Sign-off Date", "fieldtype": "Date", "insert_after": "customer_signoff_by"}]
	create_custom_fields(fields, update=True)


# ------------------------------------------------------------------ Sales Order -> Work Orders
def work_order_warehouses(company):
	"""(WIP, Finished Goods) warehouses: v16 keeps them on the Company; older Manufacturing Settings are the fallback."""
	wip, fg = frappe.db.get_value("Company", company, ["default_wip_warehouse", "default_fg_warehouse"]) or (None, None)
	if not (wip and fg):
		ms = frappe.get_single("Manufacturing Settings")
		wip, fg = wip or ms.get("default_wip_warehouse"), fg or ms.get("default_fg_warehouse")
	return wip, fg


@frappe.whitelist()
def make_work_orders(sales_order):
	frappe.has_permission("Work Order", "create", throw=True)
	so = frappe.get_doc("Sales Order", sales_order)
	if so.docstatus != 1:
		frappe.throw(_("Submit the Sales Order first"))
	wip, fg = work_order_warehouses(so.company)
	if not (wip and fg):
		frappe.throw(_("Set the default Work-in-Progress and Finished Goods warehouses on Company {0}").format(so.company))
	made, problems = [], []
	for i in so.items:
		if not i.get("product_design"):
			continue
		if frappe.db.exists("Work Order", {"sales_order_item": i.name, "docstatus": ["<", 2]}):
			continue
		bom = frappe.db.get_value("BOM", {"item": i.item_code, "product_design": i.product_design, "docstatus": 1, "is_active": 1}, "name")
		if not bom:
			problems.append(_("{0}: no submitted BOM for design {1} (create it from the Estimate, review and submit it)").format(i.item_code, i.product_design))
			continue
		wo = frappe.get_doc({"doctype": "Work Order", "production_item": i.item_code, "bom_no": bom, "qty": flt(i.qty), "company": so.company,
			"sales_order": so.name, "sales_order_item": i.name, "project": so.get("project"), "fg_warehouse": fg, "wip_warehouse": wip,
			"planned_start_date": so.get("delivery_date") and getdate(so.delivery_date)})
		wo.get_items_and_operations_from_bom()  # the Work Order form does this on the client; without it there are no required items or operations, hence no Job Cards
		wo.insert()
		made.append(wo.name)
	if problems and not made:
		frappe.throw("<br>".join(problems))
	return {"work_orders": made, "skipped": problems}


# ------------------------------------------------------------------ Delivery Note QC gate
def delivery_note_gate(doc, method=None):
	if not frappe.db.get_single_value("BOQ Settings", "require_qc_before_dispatch"):
		return
	so_items = [i.so_detail for i in doc.items if i.get("so_detail")]
	if not so_items:
		return
	wos = frappe.get_all("Work Order", filters={"sales_order_item": ["in", so_items], "docstatus": ["<", 2]}, pluck="name")
	if not wos:
		return
	ins = frappe.get_all("Fabrication Inspection", filters={"work_order": ["in", wos]}, fields=["work_order", "status"])
	blockers = dispatch_rules.dispatch_blockers(wos, ins)
	if blockers:
		frappe.throw(_("Dispatch blocked by quality checks:<br>{0}").format("<br>".join(blockers)), title=_("Quality gate"))


# ------------------------------------------------------------------ Installation Note
def installation_prefill(doc, method=None):
	if doc.meta.has_field("installation_checks") and not doc.get("installation_checks"):
		for c in INSTALL_CHECKS:
			doc.append("installation_checks", {"check_name": c})


def installation_gate(doc, method=None):
	if not doc.meta.has_field("installation_checks"):
		return
	problems = dispatch_rules.signoff_problems([{"check_name": c.check_name, "result": c.result} for c in doc.installation_checks],
		doc.get("customer_signoff_by"), doc.get("customer_signoff_date"))
	if problems:
		frappe.throw(_("Installation cannot be submitted:<br>{0}").format("<br>".join(problems)))
