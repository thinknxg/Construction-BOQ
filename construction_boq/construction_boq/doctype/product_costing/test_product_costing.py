"""Integration tests (need a site): bench --site <site> run-tests --app construction_boq --doctype 'Product Costing'"""
import frappe
from frappe.tests import IntegrationTestCase

from construction_boq.utils import catalogue_importer


class TestCosting(IntegrationTestCase):
	def test_item_classification_field(self):
		self.assertTrue(frappe.get_meta("Item").has_field("window_component_type"))

	def test_email_templates_seeded(self):
		self.assertTrue(frappe.db.exists("Email Template", "thinkNXG Window Quotation Cover"))

	def test_colour_surcharge_cannot_be_negative(self):
		c = frappe.get_doc({"doctype": "Colour", "colour_name": "_T neg", "surcharge_percent": -5})
		self.assertRaises(frappe.ValidationError, c.insert)

	def test_catalogue_template_header(self):
		self.assertTrue(catalogue_importer.template().startswith("profile_code,material_type,profile_system,stock_length"))
