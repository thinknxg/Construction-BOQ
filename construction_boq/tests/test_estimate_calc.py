"""Pure-python tests for the Estimate formulas (no Frappe site required):
	python -m unittest construction_boq.tests.test_estimate_calc
"""
import unittest

from construction_boq.utils import estimate_calc as c


class TestEstimateCalc(unittest.TestCase):
	def test_spec_examples(self):
		self.assertEqual(c.total_lm(120, 100, 5), 11.00)
		self.assertEqual(c.perimeter(120, 100), 4.40)
		self.assertEqual(c.total_lm(200, 150, 2), 7.00)
		self.assertEqual(c.perimeter(200, 150), 7.00)

	def test_perimeter_ignores_quantity(self):
		self.assertEqual(c.perimeter(120, 100), c.perimeter(120, 100))
		self.assertNotEqual(c.total_lm(120, 100, 1), c.total_lm(120, 100, 5))

	def test_silicone_is_perimeter_over_four(self):
		self.assertEqual(c.perimeter_qty(4.40), 1.10)
		self.assertEqual(c.perimeter_qty(7.00), 1.75)

	def test_zero_and_blank_inputs(self):
		self.assertEqual(c.total_lm(None, "", 0), 0)
		self.assertEqual(c.perimeter(None, None), 0)

	def test_rounding_half_up(self):
		self.assertEqual(c.round_half_up(1.005, 2), 1.01)
		self.assertEqual(c.total_lm(33.3, 11.1, 3), 1.33)  # 133.2/100 = 1.332

	def test_work_dimensions_do_not_mix_titles(self):
		dims = c.work_dimensions([
			{"work_title": "SW", "width": 120, "height": 100, "qty": 5},
			{"work_title": "FW", "width": 200, "height": 150, "qty": 2},
		])
		self.assertEqual(dims["SW"], {"total_lm": 11.0, "perimeter": 4.4})
		self.assertEqual(dims["FW"], {"total_lm": 7.0, "perimeter": 7.0})

	def test_auto_component_qty(self):
		dims = {"SW": {"total_lm": 11.0, "perimeter": 4.4}, "FW": {"total_lm": 7.0, "perimeter": 7.0}}
		args = ("FG", "SIL")
		self.assertEqual(c.auto_component_qty("FG", "SW", dims, *args), 11.0)
		self.assertEqual(c.auto_component_qty("SIL", "SW", dims, *args), 1.1)
		self.assertEqual(c.auto_component_qty("FG", "FW", dims, *args), 7.0)
		self.assertEqual(c.auto_component_qty("SIL", "FW", dims, *args), 1.75)
		self.assertIsNone(c.auto_component_qty("AL", "SW", dims, *args))
		self.assertIsNone(c.auto_component_qty("FG", "UNKNOWN", dims, *args))

	def test_component_amount_matches_existing_rule(self):
		self.assertEqual(c.component_amount(0, 2, 10, 5), 30)
		self.assertEqual(c.component_amount(3, 2, 10, 5), 90)


if __name__ == "__main__":
	unittest.main()


class TestJsParity(unittest.TestCase):
	"""The browser formulas (public/js/estimate_enhance.js) must equal the server formulas."""

	def test_js_matches_python(self):
		import json, os, random, shutil, subprocess
		if not shutil.which("node"):
			self.skipTest("node not available")
		random.seed(7)
		cases = [[120, 100, 5], [200, 150, 2], [0, 0, 0], [33.3, 11.1, 3], [1.005, 1, 1]] + [
			[round(random.uniform(0, 400), random.choice([0, 1, 2])), round(random.uniform(0, 400), random.choice([0, 1, 2])), random.randint(0, 20)]
			for _ in range(300)]
		script = os.path.join(os.path.dirname(__file__), "js_parity_check.js")
		out = subprocess.run(["node", script], input=json.dumps(cases), capture_output=True, text=True, check=True).stdout
		for (w, h, q), (lm, per, sil, fast) in zip(cases, json.loads(out)):
			p = c.perimeter(w, h)
			self.assertEqual((lm, per, sil, fast), (c.total_lm(w, h, q), p, c.perimeter_qty(p), c.lm_qty(c.total_lm(w, h, q))), (w, h, q))
