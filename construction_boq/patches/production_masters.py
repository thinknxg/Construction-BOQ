"""Phase 5: reload production doctypes, seed fabrication-stage Operations and a standard QC checklist (idempotent).
No Workstations or Fabrication Routes are seeded: they are plant-specific and must be configured by the user."""
import frappe

from construction_boq.utils import production

# Tolerances are common starting values for window fabrication, not a standard: review them in QC Checklist Template.
CHECKLIST = "Standard Window / Door Fabrication"
CHECKS = [
	("Overall width", "Measurement", "Overall Width", 2), ("Overall height", "Measurement", "Overall Height", 2),
	("Diagonal difference", "Measurement", "Diagonal Difference", 3),
	("Corner joints tight and clean", "Pass/Fail", None, None), ("Hardware operation smooth", "Pass/Fail", None, None),
	("Glass free of scratches and chips", "Pass/Fail", None, None), ("Gaskets and sealant complete", "Pass/Fail", None, None),
]


def execute():
	for dt in ("fabrication_route_operation", "fabrication_route", "qc_checklist_item", "qc_checklist_template",
			"fabrication_inspection_reading", "fabrication_inspection", "glass_type"):
		frappe.reload_doc("Construction BOQ", "doctype", dt)
	production.setup()
	for op, kind in production.STAGES:
		if not frappe.db.exists("Operation", op):
			frappe.get_doc({"doctype": "Operation", "name": op, "instruction_type": kind or ""}).insert(ignore_permissions=True)
		elif kind and not frappe.db.get_value("Operation", op, "instruction_type"):
			frappe.db.set_value("Operation", op, "instruction_type", kind)
	if not frappe.db.exists("QC Checklist Template", CHECKLIST):
		frappe.get_doc({"doctype": "QC Checklist Template", "template_name": CHECKLIST, "items": [
			{"check_name": n, "check_type": t, "expected_basis": b, "tolerance_mm": tol} for n, t, b, tol in CHECKS]}).insert(ignore_permissions=True)
