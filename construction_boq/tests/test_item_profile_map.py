import unittest

try:
	from construction_boq.utils import item_profile as ip
except ImportError:
	raise unittest.SkipTest("needs the framework (run with bench run-tests)")


class TestItemProfileMap(unittest.TestCase):
	ITEM = {"name": "AL-X", "item_code": " AL-X ", "item_name": "X section", "image": "/f/x.png", "pf_material_type": "Aluminium", "pf_system": "S1",
		"pf_stock_length": 6000, "pf_waste_percent": 3}

	def test_code_is_the_item_code(self):
		v = ip.profile_values(self.ITEM)
		self.assertEqual((v["profile_code"], v["item"], v["description"]), ("AL-X", "AL-X", "X section"))

	def test_fields_map_both_ways(self):
		v = ip.profile_values(self.ITEM)
		self.assertEqual((v["material_type"], v["profile_system"], v["waste_factor_percent"]), ("Aluminium", "S1", 3))
		self.assertEqual(ip.item_values(v)["pf_system"], "S1")

	def test_required_fields(self):
		self.assertEqual(ip.missing_fields({}), list(ip.REQUIRED))
		self.assertEqual(ip.missing_fields(self.ITEM), [])
		self.assertEqual(ip.missing_fields(dict(self.ITEM, pf_stock_length=None)), [])          # stock length is optional

	def test_every_mapped_field_has_a_custom_field(self):
		names = {d["fieldname"] for d in ip.custom_field_defs()}
		self.assertTrue({i for i, _p in ip.FIELD_MAP} <= names)
		self.assertTrue({"is_profile", "profile"} <= names)
