import frappe
from frappe.tests import IntegrationTestCase


class IntegrationTestGlassCuttingPlan(IntegrationTestCase):
	def test_needs_exactly_one_source(self):
		d = frappe.get_doc({"doctype": "Glass Cutting Plan"})
		self.assertRaises(frappe.ValidationError, d.insert)
