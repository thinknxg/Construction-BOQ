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

	def test_costing_net_and_variance(self):
		self.assertEqual(c.costing_net(1000, 4, 300, True), 1200.0)       # uses the cost sheet price x qty
		self.assertEqual(c.costing_net(1000, 4, 300, False), 1000.0)      # not switched on
		self.assertEqual(c.costing_net(1000, 4, 0, True), 1000.0)         # nothing to use
		self.assertEqual(c.costing_variance(1000, 4, 200), 25.0)          # built 250 vs sheet 200
		self.assertEqual(c.costing_variance(600, 4, 200), -25.0)
		self.assertIsNone(c.costing_variance(1000, 0, 200))
		self.assertIsNone(c.costing_variance(1000, 4, 0))
		self.assertTrue(c.exceeds_threshold(25.0, 10) and c.exceeds_threshold(-25.0, 10))
		self.assertFalse(c.exceeds_threshold(10.0, 10))                    # exactly at the limit is not over it
		self.assertFalse(c.exceeds_threshold(50.0, 0))                     # 0 switches the warning off
		self.assertFalse(c.exceeds_threshold(None, 10))

	def test_unit_rate(self):
		self.assertEqual(c.unit_rate(1000, 4), 250.0)
		self.assertEqual(c.unit_rate(100, 3), 33.333)
		self.assertEqual(c.unit_rate(100, 0), 0.0)
		self.assertEqual(c.unit_rate(None, None), 0.0)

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
		self.assertEqual((dims["SW"]["total_lm"], dims["SW"]["perimeter"]), (11.0, 4.4))
		self.assertEqual((dims["FW"]["total_lm"], dims["FW"]["perimeter"]), (7.0, 7.0))

	RULES = {
		"FG": {"basis": "Total LM", "divisor": 1, "multiplier": 1},
		"SIL": {"basis": "Perimeter", "divisor": 4, "multiplier": 1},
		"GL": {"basis": "Area", "divisor": 1, "multiplier": 1.05},
		"HW": {"basis": "Quantity", "divisor": 1, "multiplier": 2},
	}

	def test_auto_component_qty_rules(self):
		dims = {"SW": {"total_lm": 11.0, "perimeter": 4.4, "area": 6.0, "qty": 5.0}, "FW": {"total_lm": 7.0, "perimeter": 7.0, "area": 6.0, "qty": 2.0}}
		q = lambda g, w: c.auto_component_qty(g, w, dims, self.RULES)
		self.assertEqual(q("FG", "SW"), 11.0)
		self.assertEqual(q("SIL", "SW"), 1.1)
		self.assertEqual(q("FG", "FW"), 7.0)
		self.assertEqual(q("SIL", "FW"), 1.75)
		self.assertEqual(q("GL", "SW"), 6.3)
		self.assertEqual(q("HW", "FW"), 4.0)
		self.assertIsNone(q("AL", "SW"))
		self.assertIsNone(q("FG", "UNKNOWN"))
		self.assertIsNone(c.auto_component_qty("FG", "SW", dims, {}))

	def test_work_dimensions_area_and_qty(self):
		d = c.work_dimensions([{"work_title": "SW", "width": 120, "height": 100, "qty": 5}])["SW"]
		self.assertEqual((d["area"], d["qty"]), (6.0, 5.0))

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
		rules = TestEstimateCalc.RULES
		works = [{"work_title": "T%d" % (i % 40), "width": round(random.uniform(0, 400), random.choice([0, 1, 2])),
			"height": round(random.uniform(0, 400), random.choice([0, 1, 2])), "qty": random.randint(0, 20)} for i in range(300)]
		works += [{"work_title": "X", "width": 120, "height": 100, "qty": 5}, {"work_title": "X", "width": 33.3, "height": 11.1, "qty": 3},
			{"work_title": "Y", "width": 1.005, "height": 1, "qty": 1}]
		script = os.path.join(os.path.dirname(__file__), "js_parity_check.js")
		out = json.loads(subprocess.run(["node", script], input=json.dumps({"works": works, "rules": rules}),
			capture_output=True, text=True, check=True).stdout)
		dims = c.work_dimensions(works)
		self.assertEqual(out["dims"], dims)
		for title in dims:
			for g in rules:
				self.assertEqual(out["qty"][title][g], c.auto_component_qty(g, title, dims, rules), (title, g))
		for i, w in enumerate(works):
			w["net"] = round(random.uniform(0, 5000), 3)
		out = json.loads(subprocess.run(["node", script], input=json.dumps({"works": works, "rules": rules}),
			capture_output=True, text=True, check=True).stdout)
		for i, w in enumerate(works):
			self.assertEqual(out["unit"][i], c.unit_rate(w["net"], w["qty"]), w)
		for w in works:
			w["cprice"] = random.choice([0, round(random.uniform(1, 2000), 2)])
			w["use"] = random.choice([0, 1])
			w["limit"] = random.choice([0, 5, 10])
		out = json.loads(subprocess.run(["node", script], input=json.dumps({"works": works, "rules": rules}),
			capture_output=True, text=True, check=True).stdout)
		for i, w in enumerate(works):
			var = c.costing_variance(w["net"], w["qty"], w["cprice"])
			self.assertEqual(out["cost"][i], [c.costing_net(w["net"], w["qty"], w["cprice"], w["use"]), var, c.exceeds_threshold(var, w["limit"])], w)
		for w in works[:50]:
			self.assertEqual(out["row"][works.index(w)], [c.total_lm(w["width"], w["height"], w["qty"]), c.perimeter(w["width"], w["height"])])
