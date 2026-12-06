import unittest

from construction_boq.utils import work_filter as wf

SYSTEMS = [
	{"name": "ALU-SLIDE", "material_type": "Aluminium", "product_category": "Window"},
	{"name": "ALU-DOOR", "material_type": "Aluminium", "product_category": "Door"},
	{"name": "UPVC-WIN", "material_type": "uPVC", "product_category": ""},
]
PROFILES = [
	{"item": "P-ALU-SL", "material_type": "Aluminium", "profile_system": "ALU-SLIDE"},
	{"item": "P-ALU-DR", "material_type": "Aluminium", "profile_system": "ALU-DOOR"},
	{"item": "P-UPVC", "material_type": "uPVC", "profile_system": "UPVC-WIN"},
	{"item": "P-LOOSE-ALU", "material_type": "Aluminium", "profile_system": None},
	{"item": "P-SHARED", "material_type": "Aluminium", "profile_system": "ALU-DOOR"},
	{"item": "P-SHARED", "material_type": "Aluminium", "profile_system": "ALU-SLIDE"},
]
HW = [{"profile_system": "ALU-SLIDE", "items": ["H-ROLLER", "H-LOCK"]}, {"profile_system": "ALU-DOOR", "items": ["H-HINGE", "H-LOCK"]}]


class TestWorkFilter(unittest.TestCase):
	def ex(self, **kw):
		return wf.excluded_items(PROFILES, HW, SYSTEMS, **kw)

	def test_no_restriction_when_work_has_nothing_set(self):
		self.assertEqual(self.ex(), [])

	def test_material_only(self):
		self.assertEqual(self.ex(material_type="Aluminium"), ["P-UPVC"])
		self.assertEqual(self.ex(material_type="uPVC"), ["H-HINGE", "H-LOCK", "H-ROLLER", "P-ALU-DR", "P-ALU-SL", "P-LOOSE-ALU", "P-SHARED"])

	def test_category_narrows_systems(self):
		r = self.ex(material_type="Aluminium", product_category="Window")
		self.assertIn("P-ALU-DR", r); self.assertIn("H-HINGE", r); self.assertIn("P-UPVC", r)
		self.assertNotIn("P-ALU-SL", r); self.assertNotIn("H-ROLLER", r); self.assertNotIn("P-SHARED", r)

	def test_shared_hardware_kept_if_any_allowed_system_uses_it(self):
		self.assertNotIn("H-LOCK", self.ex(profile_system="ALU-SLIDE"))
		self.assertNotIn("H-LOCK", self.ex(profile_system="ALU-DOOR"))
		self.assertIn("H-ROLLER", self.ex(profile_system="ALU-DOOR"))

	def test_explicit_system_wins(self):
		r = self.ex(profile_system="ALU-SLIDE", material_type="Aluminium")
		self.assertIn("P-ALU-DR", r); self.assertIn("P-UPVC", r); self.assertNotIn("P-SHARED", r)

	def test_system_less_profile_follows_material(self):
		self.assertNotIn("P-LOOSE-ALU", self.ex(material_type="Aluminium"))
		self.assertIn("P-LOOSE-ALU", self.ex(material_type="uPVC"))

	def test_unclassified_items_never_excluded(self):
		self.assertNotIn("GLASS-6MM", self.ex(material_type="uPVC"))


if __name__ == "__main__":
	unittest.main()
