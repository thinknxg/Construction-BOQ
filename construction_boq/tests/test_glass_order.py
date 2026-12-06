import unittest

from construction_boq.utils import glass_order as go

ROWS = [
	{"glass_type": "6mm", "width_mm": 500, "height_mm": 1000, "qty": 4, "area_m2": 2.0},
	{"glass_type": "6mm", "width_mm": 500, "height_mm": 1000, "qty": 2, "area_m2": 1.0},
	{"glass_type": "6mm", "width_mm": 800, "height_mm": 1000, "qty": 1, "area_m2": 0.8},
	{"glass_type": "IGU", "width_mm": 400, "height_mm": 400, "qty": 3, "area_m2": 0.48},
	{"glass_type": None, "width_mm": 300, "height_mm": 300, "qty": 1, "area_m2": 0.09},
]
TYPES = {"6mm": {"thickness_mm": 6, "wastage_percent": 10, "processing_charge_per_sqm": 2.5, "supplier": "S1"},
	"IGU": {"thickness_mm": 24, "wastage_percent": 0, "processing_charge_per_sqm": 0}}


class TestGlassOrder(unittest.TestCase):
	def test_grouping_and_totals(self):
		out = go.summarise(ROWS, TYPES)
		lines = [(r["glass_type"], r["width_mm"], r["height_mm"], r["qty"]) for r in out if not r["is_total"]]
		self.assertEqual(lines, [("6mm", 800, 1000, 1), ("6mm", 500, 1000, 6), ("IGU", 400, 400, 3), (go.NO_TYPE, 300, 300, 1)])
		t = {r["glass_type"]: r for r in out if r["is_total"]}
		self.assertEqual((t["6mm"]["qty"], t["6mm"]["area_m2"], t["6mm"]["order_area_m2"], t["6mm"]["processing_charge"]), (7, 3.8, 4.18, 9.5))
		self.assertEqual((t["IGU"]["order_area_m2"], t["IGU"]["wastage_percent"]), (0.48, 0))
		self.assertEqual((t[go.NO_TYPE]["order_area_m2"], t[go.NO_TYPE]["supplier"]), (0.09, None))

	def test_order_and_empty(self):
		self.assertEqual(go.summarise([], TYPES), [])
		order = [r["glass_type"] for r in go.summarise(ROWS, TYPES) if r["is_total"]]
		self.assertEqual(order, ["6mm", "IGU", go.NO_TYPE])      # unassigned panes listed last


if __name__ == "__main__":
	unittest.main()
