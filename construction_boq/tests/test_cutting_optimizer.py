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


class TestExactSearch(unittest.TestCase):
	PCS = [24, 25, 66, 26, 39, 40, 35, 37]

	def _pcs(self):
		return [{"length_mm": x} for x in self.PCS]

	def test_exact_beats_the_heuristic_and_proves_it(self):
		heur = co.optimise(self._pcs(), 100)
		self.assertEqual(heur["summary"]["stock_bars"], 4)
		self.assertEqual(heur["summary"]["lower_bound_bars"], 3)
		self.assertFalse(heur["summary"]["proven_optimal"])                       # heuristic alone: not proven
		ex = co.optimise(self._pcs(), 100, exact=True)
		self.assertEqual(ex["summary"]["stock_bars"], 3)
		self.assertTrue(ex["summary"]["proven_optimal"] and ex["summary"]["exact_ran"])
		self.assertEqual(sorted(p["length_mm"] for b in ex["bars"] for p in b["pieces"]), sorted(self.PCS))
		for b in ex["bars"]:
			self.assertLessEqual(b["used_mm"], b["length_mm"])

	def test_node_limit_leaves_the_heuristic_unproven(self):
		r = co.optimise(self._pcs(), 100, exact=True, node_limit=3)
		self.assertEqual(r["summary"]["stock_bars"], 4)
		self.assertFalse(r["summary"]["proven_optimal"])

	def test_bound_meets_heuristic(self):
		r = co.optimise([{"length_mm": 50}, {"length_mm": 50}], 100)
		self.assertTrue(r["summary"]["proven_optimal"] and not r["summary"]["exact_ran"])

	def test_exact_with_remnants_and_kerf(self):
		pcs = [{"length_mm": x} for x in (60, 60, 45, 45, 30, 30, 20)]
		r = co.optimise(pcs, 100, kerf=2, remnants=[70, 40], exact=True)
		self.assertTrue(r["summary"]["proven_optimal"])
		self.assertLessEqual(r["summary"]["stock_bars"], co.optimise(pcs, 100, kerf=2, remnants=[70, 40])["summary"]["stock_bars"])
		self.assertEqual(sum(len(b["pieces"]) for b in r["bars"]), 7)
		for b in r["bars"]:
			self.assertLessEqual(sum(p["length_mm"] + 2 for p in b["pieces"]), b["length_mm"] + 1e-9)

	def test_large_plans_skip_the_search(self):
		pcs = [{"length_mm": 30 + i % 40} for i in range(80)]
		r = co.optimise(pcs, 100, exact=True, max_exact_pieces=60)
		self.assertFalse(r["summary"]["exact_ran"])
