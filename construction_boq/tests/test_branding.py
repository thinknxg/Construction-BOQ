"""python -m unittest construction_boq.tests.test_branding"""
import unittest

from construction_boq.utils import branding as b


class TestBranding(unittest.TestCase):
	def test_only_blank_fields_filled(self):
		self.assertEqual(set(b.missing({})), set(b.DEFAULTS))
		out = b.missing({"app_name": "Acme", "splash_image": "  ", "favicon": None, "footer_powered": "x"})
		self.assertEqual(set(out), {"splash_image", "favicon"})
