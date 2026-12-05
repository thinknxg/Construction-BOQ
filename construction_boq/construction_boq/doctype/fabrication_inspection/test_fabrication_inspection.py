"""Integration tests (need a site): bench --site <site> run-tests --app construction_boq --doctype 'Fabrication Inspection'"""
import frappe
from frappe.tests import IntegrationTestCase

from construction_boq.utils import production


class TestProduction(IntegrationTestCase):
	def test_stage_operations_seeded(self):
		for op, kind in production.STAGES:
			self.assertTrue(frappe.db.exists("Operation", op), op)
		self.assertEqual(frappe.db.get_value("Operation", "Profile Cutting", "instruction_type"), "Cutting List")

	def test_custom_fields_present(self):
		for dt, f in (("BOM", "product_design"), ("Work Order", "product_design"), ("Job Card", "cutting_instructions"), ("Operation", "instruction_type")):
			self.assertTrue(frappe.get_meta(dt).has_field(f), (dt, f))

	def test_bom_requires_approved_design(self):
		d = frappe.get_all("Product Design", filters={"status": ["!=", "Approved"]}, pluck="name", limit=1)
		if d:
			self.assertRaises(frappe.ValidationError, production.make_bom, d[0], "_Test Item")

	def test_inspection_pass_fail(self):
		tpl = frappe.get_doc({"doctype": "QC Checklist Template", "template_name": "_T tpl", "items": [
			{"check_name": "W", "check_type": "Measurement", "tolerance_mm": 2}, {"check_name": "Look", "check_type": "Pass/Fail"}]}).insert()
		ins = frappe.get_doc({"doctype": "Fabrication Inspection", "template": tpl.name, "inspected_qty": 1})
		ins.load_checklist()
		ins.readings[0].expected, ins.readings[0].actual, ins.readings[1].result = 1000, 1001.5, "Pass"
		ins.insert()
		self.assertEqual(ins.status, "Passed")
		ins.readings[0].actual = 1004
		ins.save()
		self.assertEqual(ins.status, "Failed")
