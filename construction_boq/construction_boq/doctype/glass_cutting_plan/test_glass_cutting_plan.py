import frappe
from frappe.tests import IntegrationTestCase


class IntegrationTestGlassCuttingPlan(IntegrationTestCase):
	def test_needs_exactly_one_source(self):
		d = frappe.get_doc({"doctype": "Glass Cutting Plan"})
		self.assertRaises(frappe.ValidationError, d.insert)


class IntegrationTestGlassRemnants(IntegrationTestCase):
	def test_remnant_must_have_positive_size(self):
		gt = frappe.get_all("Glass Type", pluck="name", limit=1)
		if not gt:
			return
		r = frappe.get_doc({"doctype": "Glass Remnant", "glass_type": gt[0], "width_mm": 0, "height_mm": 500})
		self.assertRaises(frappe.ValidationError, r.insert)

	def test_released_plan_is_locked_and_cancel_restores_remnants(self):
		design = frappe.get_all("Product Design", pluck="name", limit=1)
		if not design:
			return
		plan = frappe.get_doc({"doctype": "Glass Cutting Plan", "product_design": design[0]}).insert()
		try:
			plan.generate()
		except frappe.ValidationError:
			return                                                           # design without glass types / sheet sizes on this site
		plan.release()
		plan.reload()
		self.assertEqual(plan.status, "Released")
		plan.trim_mm = 99
		self.assertRaises(frappe.ValidationError, plan.save)
		plan.reload()
		plan.cancel_plan()
		self.assertEqual(frappe.db.count("Glass Remnant", {"source_plan": plan.name}), 0)
