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


class TestCostingMasters(IntegrationTestCase):
	def test_pricing_rule_rejects_bad_percentages(self):
		for kw in ({"discount_percent": 120}, {"tax_percent": -1}, {"installation_fixed": -5}):
			r = frappe.get_doc(dict({"doctype": "Window Pricing Rule", "rule_name": "_T bad", "price_tier": "Dealer", "price_list": "Standard Selling"}, **kw))
			self.assertRaises(frappe.ValidationError, r.insert)

	def test_fabrication_rule_negative_rate_and_opening_reset(self):
		r = frappe.get_doc({"doctype": "Fabrication Rule", "rule_name": "_T neg", "basis": "Per Unit", "rate": -1})
		self.assertRaises(frappe.ValidationError, r.insert)
		if not frappe.db.exists("Opening Type", "Fixed"):
			frappe.get_doc({"doctype": "Opening Type", "opening_type": "Fixed", "symbol": "Fixed"}).insert()
		ok = frappe.get_doc({"doctype": "Fabrication Rule", "rule_name": "_T ok", "basis": "Per Unit", "rate": 1, "opening_type": "Fixed"}).insert()
		self.assertFalse(ok.opening_type)       # opening type only applies to Per Panel
		ok.delete()

	def test_item_picker_search_pages_and_sort_whitelist(self):
		from construction_boq.utils import item_picker
		r = item_picker.search_items(page_length=5, sort="drop table", direction="sideways")
		self.assertLessEqual(len(r["rows"]), 5)
		self.assertGreaterEqual(r["total"], len(r["rows"]))
