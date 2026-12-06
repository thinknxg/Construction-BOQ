"""Static consistency of the demo dataset definition (no database)."""
import unittest

from construction_boq.demo import data as D


class TestDemoData(unittest.TestCase):
	def test_volumes_meet_the_brief(self):
		self.assertGreaterEqual(len(D.CUSTOMERS), 3)
		self.assertGreaterEqual(len(D.SUPPLIERS), 5)
		self.assertGreaterEqual(len(D.ITEMS) + len(D.FINISHED), 40)
		self.assertEqual(len(D.COLOUR_AMOUNT), 6)
		self.assertEqual(len(D.PROJECTS), 3)
		self.assertEqual(len(D.SALES), 3)
		self.assertEqual(len(D.QC_CHECKS), 8)

	def test_works_total_at_least_fifteen(self):
		total = sum(len(next(t for n, t in D.TEMPLATES.items() if n == e[1])["works"]) for e in D.ESTIMATES)
		self.assertGreaterEqual(total, 15)

	def test_every_sale_points_at_a_defined_estimate(self):
		ids = {e[0] for e in D.ESTIMATES}
		for est, qt, so, _d, _po in D.SALES:
			self.assertIn(est, ids)
			self.assertTrue(qt.startswith("DEMO-QT-") and so.startswith("DEMO-SO-"))

	def test_projects_use_independent_rates(self):
		rates = {(e[6], e[7]) for e in D.ESTIMATES if e[2] > 0}
		self.assertEqual(len(rates), 2)                                   # two small projects, two different override pairs
		self.assertNotIn((D.LABOUR_RATE, D.TRANSPORT_RATE), rates)

	def test_no_estimate_uses_a_variant(self):
		for e in D.ESTIMATES:
			self.assertNotIn("variant", " ".join(str(x).lower() for x in e))

	def test_demo_codes_are_unique(self):
		codes = [i[0] for i in D.ITEMS] + [i[0] for i in D.FINISHED]
		self.assertEqual(len(codes), len(set(codes)))

	def test_material_request_plan_has_all_states(self):
		self.assertEqual({s for _a, _b, s in D.MR_PLAN}, {"received", "ordered", "pending"})
