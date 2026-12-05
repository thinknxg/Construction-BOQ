import unittest

from construction_boq.utils import costing as c


ROWS = [{"item_code": "FR", "qty": 7.5, "uom": "m", "source": "Profile FR"}, {"item_code": "G", "qty": 1.65, "uom": "m2", "source": "Glass G6"},
	{"item_code": "RL", "qty": 4, "uom": "Nos", "source": "Hardware"}]


class TestCosting(unittest.TestCase):
	def test_price_priority_and_missing(self):
		rows, miss = c.price_rows(ROWS, {"FR": 10.0, "G": 20}, {"FR": 99, "RL": 1.25})
		self.assertEqual([(r["item_code"], r["rate"], r["rate_source"]) for r in rows], [("FR", 10.0, "Price List"), ("G", 20, "Price List"), ("RL", 1.25, "Profile Cost")])
		self.assertEqual(miss, [])
		_, miss = c.price_rows(ROWS, {"FR": 10}, {})
		self.assertEqual(miss, ["G", "RL"])

	def test_zero_rate_is_a_valid_price(self):
		rows, miss = c.price_rows(ROWS[:1], {"FR": 0})
		self.assertEqual((miss, rows[0]["amount"]), ([], 0))

	def test_sheet(self):
		rows, _ = c.price_rows(ROWS, {"FR": 10.0, "G": 20, "RL": 2.5})
		self.assertEqual([r["amount"] for r in rows], [75.0, 33.0, 10.0])
		s = c.cost_sheet(rows, labour=12.0, colour_surcharge_percent=10, overhead_percent=10, margin_percent=20, qty=3)
		self.assertEqual(s["material"], 118.0)
		self.assertEqual(s["colour_surcharge"], 7.5)        # profile rows only
		self.assertEqual(s["subtotal"], 137.5)
		self.assertEqual(s["overhead"], 13.75)
		self.assertEqual(s["unit_cost"], 151.25)
		self.assertEqual(s["margin"], 30.25)
		self.assertEqual(s["unit_price"], 181.5)
		self.assertEqual((s["total_cost"], s["total_price"]), (453.75, 544.5))

	def test_labour(self):
		self.assertEqual(c.labour_cost([{"time_in_mins": 30, "hour_rate": 20}, {"time_in_mins": 15, "hour_rate": 40}]), 20.0)
		self.assertEqual(c.labour_cost([]), 0.0)

	def test_negative_percent_rejected(self):
		with self.assertRaises(c.CostingError):
			c.cost_sheet([], margin_percent=-1)


if __name__ == "__main__":
	unittest.main()
