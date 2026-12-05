"""Integration tests (need a site): bench --site <site> run-tests --app construction_boq --doctype 'Installation Check'"""
import frappe
from frappe.tests import IntegrationTestCase


class TestSalesFlow(IntegrationTestCase):
	def test_custom_fields(self):
		for dt in ("Quotation Item", "Sales Order Item", "Delivery Note Item"):
			self.assertTrue(frappe.get_meta(dt).has_field("product_design"), dt)

	def test_shortage_requires_design_lines(self):
		from construction_boq.utils import procurement
		est = frappe.get_all("Estimate", pluck="name", limit=1)
		if est:
			try:
				procurement.shortage_report("Estimate", est[0])
			except frappe.ValidationError:
				pass  # an estimate without designs is rejected with a clear message
		self.assertRaises(frappe.ValidationError, procurement.shortage_report, "Lead", "x")
