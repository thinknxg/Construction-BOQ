"""Integration tests (need a site): bench --site <site> run-tests --app construction_boq --doctype 'Cutting Plan'"""
import frappe
from frappe.tests import IntegrationTestCase

from construction_boq.utils import cutting_plan


class TestCuttingPlan(IntegrationTestCase):
	def test_needs_exactly_one_source(self):
		d = frappe.get_doc({"doctype": "Cutting Plan"})
		self.assertRaises(frappe.ValidationError, d.insert)

	def test_export_formats_listed(self):
		self.assertIn("Generic CSV", cutting_plan.export_formats())

	def test_release_and_cancel_remnants(self):
		prof = frappe.get_all("Profile", pluck="name", limit=1)
		if not prof:
			return
		rem = frappe.get_doc({"doctype": "Profile Remnant", "profile": prof[0], "length_mm": 1500}).insert()
		plan = frappe.get_doc({"doctype": "Cutting Plan", "product_design": frappe.get_all("Product Design", pluck="name", limit=1) or None})
		if not plan.product_design:
			return
		plan.insert()
		plan.generate()
		plan.release()
		self.assertEqual(frappe.db.get_value("Profile Remnant", rem.name, "status") in ("Available", "Used"), True)
		plan.cancel_plan()
		self.assertEqual(frappe.db.get_value("Profile Remnant", rem.name, "status"), "Available")


class TestCuttingPlanOptimality(IntegrationTestCase):
	def test_plan_reports_its_bound(self):
		design = frappe.get_all("Product Design", pluck="name", limit=1)
		if not design:
			return
		plan = frappe.get_doc({"doctype": "Cutting Plan", "product_design": design[0], "exact_search": 1}).insert()
		plan.generate()
		self.assertGreaterEqual(plan.stock_bars, plan.lower_bound_bars)
		self.assertTrue(plan.optimality_note)
		if plan.proven_optimal:
			self.assertIn("proven minimum", plan.optimality_note)
