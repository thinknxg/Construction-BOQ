import unittest

from construction_boq.utils import opening_rules as orr

RULES = {"Sliding": {"min_width_mm": 600, "max_width_mm": 1500, "min_height_mm": 0, "max_height_mm": 2400, "requires_direction": 1, "product_category": "Window"},
	"Fixed": {}}


def panel(w, h, op, d=None, c=1, r=1):
	return {"column_no": c, "row_no": r, "width": w, "height": h, "opening_type": op, "direction": d}


class TestOpeningRules(unittest.TestCase):
	def test_all_fine(self):
		self.assertEqual(orr.check_panels([panel(100, 150, "Sliding", "Left"), panel(300, 300, "Fixed")], RULES, "Window"), [])

	def test_limits_are_in_mm_from_cm(self):
		p = orr.check_panels([panel(50, 150, "Sliding", "Left"), panel(160, 250, "Sliding", "Right", c=2)], RULES, "Window")
		self.assertEqual(len(p), 3)
		self.assertIn("C1R1 (Sliding): width 500 mm is below the minimum 600 mm", p)
		self.assertIn("C2R1 (Sliding): width 1600 mm is above the maximum 1500 mm", p)
		self.assertIn("C2R1 (Sliding): height 2500 mm is above the maximum 2400 mm", p)

	def test_direction_and_category(self):
		p = orr.check_panels([panel(100, 100, "Sliding")], RULES, "Door")
		self.assertEqual(len(p), 2)
		self.assertTrue(any("choose a direction" in x for x in p))
		self.assertTrue(any("meant for Window, not Door" in x for x in p))
		self.assertEqual(orr.check_panels([panel(100, 100, "Sliding", "Left")], RULES, None), [])   # no design category: not checked

	def test_unknown_opening_type_ignored(self):
		self.assertEqual(orr.check_panels([panel(1, 1, "Mystery")], RULES), [])

	def test_definition_validation(self):
		self.assertEqual(orr.validate_limits({"min_width_mm": 500, "max_width_mm": 400}), ["Minimum width is greater than the maximum"])
		self.assertEqual(orr.validate_limits({"min_height_mm": -1}), ["min_height_mm cannot be negative"])
		self.assertEqual(orr.validate_limits({}), [])


if __name__ == "__main__":
	unittest.main()
