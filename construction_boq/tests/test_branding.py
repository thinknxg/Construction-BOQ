"""python -m unittest construction_boq.tests.test_branding"""
import unittest

from construction_boq.utils import branding as b


class TestBranding(unittest.TestCase):
	def test_only_blank_or_stock_fields_filled(self):
		self.assertEqual(set(b.missing({})), set(b.DEFAULTS))
		out = b.missing({"app_name": "Acme", "app_logo": "/files/acme.png", "splash_image": "  ", "favicon": None, "footer_powered": "x"})
		self.assertEqual(set(out), {"splash_image", "favicon"})

	def test_stock_frappe_and_erpnext_values_are_replaced(self):
		out = b.missing({"app_name": "Frappe", "app_logo": "/assets/frappe/images/frappe-framework-logo.svg", "splash_image": "/assets/erpnext/images/erpnext-logo.svg",
			"favicon": "/files/own.ico", "footer_powered": "Powered by thinkNXG"})
		self.assertEqual(set(out), {"app_name", "app_logo", "splash_image"})
