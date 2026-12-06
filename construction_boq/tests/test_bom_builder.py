"""python -m unittest construction_boq.tests.test_bom_builder"""
import unittest

from construction_boq.utils import bom_builder as b

ENG = {
	"consumption": [{"profile": "FR", "required_m": 7.371, "bars": 2}, {"profile": "SA", "required_m": 3.0, "bars": 1}],
	"glass": [{"glass_type": "G6", "area_m2": 1.0, "qty": 1}, {"glass_type": "G6", "area_m2": 0.5, "qty": 1}],
	"hardware": [{"item_code": "ROLLER", "qty": 4}],
}


class TestBomBuilder(unittest.TestCase):
	def test_metre_and_bar_profiles(self):
		rows, probs = b.build_items(ENG, {"FR": {"item": "I-FR", "stock_uom": "Meter"}, "SA": {"item": "I-SA", "stock_uom": "Nos"}},
			{"G6": {"item": "I-G", "stock_uom": "Square Meter", "wastage_percent": 10}}, {"ROLLER": "Nos"})
		self.assertEqual(probs, [])
		m = {r["item_code"]: r["qty"] for r in rows}
		self.assertEqual(m, {"I-FR": 7.371, "I-SA": 1.0, "I-G": 1.65, "ROLLER": 4.0})  # glass 1.5 m2 + 10 %

	def test_bar_costing_length_used(self):
		eng = {"consumption": [{"profile": "SA", "required_m": 3.0, "bars": 1, "stock_length_m": 6.0}]}
		pr = {"SA": {"item": "I-SA", "stock_uom": "Nos"}}
		self.assertEqual(b.build_items(eng, pr, {}, {})[0][0]["qty"], 1.0)
		self.assertEqual(b.build_items(eng, pr, {}, {}, "Length used")[0][0]["qty"], 0.5)
		_, probs = b.build_items({"consumption": [{"profile": "SA", "required_m": 3.0, "bars": 1}]}, pr, {}, {}, "Length used")
		self.assertEqual(len(probs), 1)

	def test_glass_by_count(self):
		rows, _ = b.build_items({"glass": ENG["glass"]}, {}, {"G6": {"item": "I-G", "stock_uom": "Nos"}}, {})
		self.assertEqual(rows[0]["qty"], 2.0)

	def test_same_item_merged(self):
		rows, _ = b.build_items({"consumption": [{"profile": "A", "required_m": 1, "bars": 1}, {"profile": "B", "required_m": 2, "bars": 1}]},
			{"A": {"item": "X", "stock_uom": "m"}, "B": {"item": "X", "stock_uom": "m"}}, {}, {})
		self.assertEqual([(r["item_code"], r["qty"]) for r in rows], [("X", 3.0)])

	def test_all_problems_reported_not_guessed(self):
		rows, probs = b.build_items(ENG, {"FR": {"item": None, "stock_uom": "Meter"}, "SA": {"item": "I-SA", "stock_uom": "Kg"}},
			{"G6": {"item": None, "stock_uom": "Nos"}}, {"ROLLER": "Kg"})
		self.assertEqual(rows, [])
		self.assertEqual(len(probs), 4)
		self.assertTrue(any("Kg" in p for p in probs))

	def test_missing_glass_type_reported(self):
		_, probs = b.build_items({"glass": [{"glass_type": None, "area_m2": 1, "qty": 1}]}, {}, {}, {})
		self.assertEqual(probs, ["A panel has no Glass Type"])

	def test_bars_need_stock_length(self):
		_, probs = b.build_items({"consumption": [{"profile": "A", "required_m": 1, "bars": None}]}, {"A": {"item": "X", "stock_uom": "Nos"}}, {}, {})
		self.assertEqual(len(probs), 1)


if __name__ == "__main__":
	unittest.main()
