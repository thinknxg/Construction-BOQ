import unittest

from construction_boq.utils import cutting_optimizer as co


def P(*lengths):
	return co.expand([{"length_mm": l, "qty": 1} for l in lengths])


class TestOptimizer(unittest.TestCase):
	def test_perfect_fit_two_bars(self):
		r = co.optimise(P(3000, 3000, 2000, 4000), 6000)
		self.assertEqual(r["summary"]["stock_bars"], 2)
		self.assertEqual(r["summary"]["utilisation_percent"], 100.0)

	def test_beats_naive_order(self):
		# naive in-order fill needs 3 bars; sorted packing needs 2
		r = co.optimise(P(2000, 4000, 2000, 4000), 6000)
		self.assertEqual(r["summary"]["stock_bars"], 2)

	def test_kerf_and_allowance_counted(self):
		# 3 x 2000 = 6000 fits only without kerf
		self.assertEqual(co.optimise(P(2000, 2000, 2000), 6000)["summary"]["stock_bars"], 1)
		self.assertEqual(co.optimise(P(2000, 2000, 2000), 6000, kerf=5)["summary"]["stock_bars"], 2)
		self.assertEqual(co.optimise(P(2000, 2000, 2000), 6000, allowance=2)["summary"]["stock_bars"], 2)

	def test_end_trim(self):
		self.assertEqual(co.optimise(P(2950, 2950), 6000, end_trim=100)["summary"]["stock_bars"], 1)  # exactly 5900 usable
		self.assertEqual(co.optimise(P(2960, 2950), 6000, end_trim=100)["summary"]["stock_bars"], 2)

	def test_remnants_used_first_and_save_stock(self):
		r = co.optimise(P(1200, 1000), 6000, remnants=[1300, 1100])
		self.assertEqual(r["summary"]["stock_bars"], 0)
		self.assertEqual(r["summary"]["remnant_bars"], 2)

	def test_unusable_remnant_ignored_and_oversize_error(self):
		r = co.optimise(P(2000), 6000, remnants=[500])
		self.assertEqual((r["summary"]["stock_bars"], r["summary"]["remnant_bars"]), (1, 0))
		with self.assertRaises(co.CuttingError):
			co.optimise(P(7000), 6000)
		with self.assertRaises(co.CuttingError):
			co.expand([{"length_mm": 0, "qty": 1}])

	def test_reusable_offcut_flag_and_summary_consistent(self):
		r = co.optimise(P(2000, 1000), 6000, min_remnant_mm=500)
		b = r["bars"][0]
		self.assertEqual(b["offcut_mm"], 3000)
		self.assertTrue(b["reusable"])
		self.assertEqual(r["summary"]["reusable_mm"], 3000)
		self.assertEqual(r["summary"]["scrap_mm"], 0)

	def test_every_piece_placed_exactly_once(self):
		pieces = P(*([1800, 1200, 900, 2400, 600] * 7))
		r = co.optimise(pieces, 6000, kerf=4)
		self.assertEqual(sum(len(b["pieces"]) for b in r["bars"]), len(pieces))
		for b in r["bars"]:
			self.assertLessEqual(b["used_mm"], b["length_mm"] + 1e-9)

	def test_empty(self):
		self.assertEqual(co.optimise([], 6000)["bars"], [])


if __name__ == "__main__":
	unittest.main()
