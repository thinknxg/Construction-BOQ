import unittest

from construction_boq.utils import offcut_stock as os_

PROF = {"FR-1": {"item": "ITM-FR", "stock_uom": "Meter"}, "BAR": {"item": "ITM-BAR", "stock_uom": "Nos"}, "NOI": {"item": None, "stock_uom": "Meter"}}


class TestProfile(unittest.TestCase):
	def test_new_bars_return_offcuts_and_scrap(self):
		bars = [{"profile": "FR-1", "source": "Stock", "offcut_mm": 1500, "reusable": 1}, {"profile": "FR-1", "source": "Stock", "offcut_mm": 200, "reusable": 0},
			{"profile": "FR-1", "source": "Stock", "offcut_mm": 300, "reusable": 0}, {"profile": "FR-1", "source": "Remnant", "offcut_mm": 900, "reusable": 1},
			{"profile": "FR-1", "source": "Stock", "offcut_mm": 0, "reusable": 0}]
		rows, problems = os_.profile_rows(bars, PROF)
		self.assertEqual(problems, [])
		self.assertEqual([(r["kind"], r["qty"]) for r in rows], [("offcut", 1.5), ("scrap", 0.5)])           # the remnant bar is not returned again
		self.assertEqual(rows[0]["uom"], "Meter")

	def test_problems_are_listed_not_guessed(self):
		bars = [{"profile": "BAR", "source": "Stock", "offcut_mm": 800, "reusable": 1}, {"profile": "NOI", "source": "Stock", "offcut_mm": 800, "reusable": 1},
			{"profile": "NOI", "source": "Stock", "offcut_mm": 100, "reusable": 0}, {"profile": "GONE", "source": "Stock", "offcut_mm": 100, "reusable": 0}]
		rows, problems = os_.profile_rows(bars, PROF)
		self.assertEqual(rows, [])
		self.assertEqual(len(problems), 3)


class TestGlass(unittest.TestCase):
	GT = {"G6": {"item": "ITM-G6", "stock_uom": "Square Meter"}, "G8": {"item": "ITM-G8", "stock_uom": "Nos"}, "G4": {"item": None, "stock_uom": "Square Meter"}}

	def test_offcut_and_scrap_areas(self):
		sheets = [{"glass_type": "G6", "source": "Stock", "width_mm": 2000, "height_mm": 1000, "used_area_m2": 1.2, "offcut_w": 800, "offcut_h": 500, "reusable": 1},
			{"glass_type": "G6", "source": "Stock", "width_mm": 2000, "height_mm": 1000, "used_area_m2": 1.8, "reusable": 0},
			{"glass_type": "G6", "source": "Remnant", "width_mm": 900, "height_mm": 900, "used_area_m2": 0.5, "reusable": 0}]
		rows, problems = os_.glass_rows(sheets, self.GT)
		self.assertEqual(problems, [])
		by = {r["kind"]: r["qty"] for r in rows}
		self.assertEqual(by["offcut"], 0.4)                                    # 0.8 x 0.5
		self.assertAlmostEqual(by["scrap"], 0.4 + 0.2, 4)                      # 2.0 - 1.2 - 0.4, plus 2.0 - 1.8

	def test_bad_uom_and_missing_item(self):
		rows, problems = os_.glass_rows([{"glass_type": "G8", "source": "Stock", "width_mm": 1000, "height_mm": 1000, "used_area_m2": 0.5, "reusable": 0},
			{"glass_type": "G4", "source": "Stock", "width_mm": 1000, "height_mm": 1000, "used_area_m2": 0.5, "reusable": 0}], self.GT)
		self.assertEqual((rows, len(problems)), ([], 2))
