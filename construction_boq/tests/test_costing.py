import unittest

from construction_boq.utils import costing as c
from construction_boq.utils import costing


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


class TestCostSplit(unittest.TestCase):
	ROWS = [{"item_code": "P1", "qty": 10, "uom": "Metre", "source": "Profile", "amount": 100.0},
		{"item_code": "G1", "qty": 1, "uom": "Nos", "source": "Glass", "amount": 50.0}]

	def test_full_breakdown_hand_checked(self):
		s = costing.breakdown(self.ROWS, labour=20, fabrication=10, installation_rate_per_m2=5, installation_fixed=2, area_m2=2,
			colour_surcharge_percent=10, wastage_percent=5, overhead_percent=10, margin_percent=20, discount_percent=10, tax_percent=5, qty=3)
		# material 150, wastage 7.5, coating 10 (10% of the 100 profile), labour 20, fabrication 10, installation 5*2+2=12
		self.assertEqual((s["material"], s["wastage"], s["coating"], s["installation"]), (150.0, 7.5, 10.0, 12.0))
		self.assertEqual(s["subtotal"], 209.5)            # 150+7.5+10+20+10+12
		self.assertEqual(s["overhead"], 20.95)
		self.assertEqual(s["unit_cost"], 230.45)
		self.assertEqual(s["margin"], 46.09)              # 20% of 230.45 = 46.09
		self.assertEqual(s["price_before_discount"], 276.54)
		self.assertEqual(s["discount"], 27.65)
		self.assertEqual(s["net_price"], 248.89)
		self.assertEqual(s["tax"], 12.44)                 # 5% of 248.89 = 12.4445
		self.assertEqual(s["unit_price"], 261.33)
		self.assertEqual(s["total_price"], 783.99)
		self.assertEqual(s["total_tax"], 37.32)

	def test_all_zero_percentages_is_plain_sum(self):
		s = costing.breakdown(self.ROWS, labour=5)
		self.assertEqual(s["unit_price"], 155.0)
		self.assertEqual((s["wastage"], s["coating"], s["discount"], s["tax"]), (0, 0, 0, 0))

	def test_validation(self):
		for kw in ({"wastage_percent": -1}, {"discount_percent": 101}, {"tax_percent": -0.1}, {"labour": -5}, {"installation_fixed": -1}):
			with self.assertRaises(costing.CostingError):
				costing.breakdown(self.ROWS, **kw)

	def test_fabrication_rules(self):
		metrics = {"area_m2": 2.4, "perimeter_m": 6.0, "panels": 3, "panels_by_opening": {"Slide": 2, "Fixed": 1}}
		rules = [
			{"rule_name": "Unit", "basis": "Per Unit", "rate": 4},
			{"rule_name": "Area", "basis": "Per m2 Area", "rate": 10, "material_type": "Aluminium"},
			{"rule_name": "Perim", "basis": "Per m Perimeter", "rate": 1.5, "product_category": "Window"},
			{"rule_name": "Slide", "basis": "Per Panel", "rate": 3, "opening_type": "Slide"},
			{"rule_name": "AllPanels", "basis": "Per Panel", "rate": 1},
			{"rule_name": "Wood only", "basis": "Per Unit", "rate": 99, "material_type": "Wood"},
			{"rule_name": "Off", "basis": "Per Unit", "rate": 99, "disabled": 1},
		]
		total, lines = costing.fabrication_cost(rules, "Aluminium", "Window", metrics)
		self.assertEqual([l["rule"] for l in lines], ["Unit", "Area", "Perim", "Slide", "AllPanels"])
		self.assertEqual(total, 4 + 24 + 9 + 6 + 3)
		total2, _ = costing.fabrication_cost(rules, "Aluminium", "Door", metrics)
		self.assertEqual(total2, 4 + 24 + 6 + 3)           # the Window-only perimeter rule drops out

	def test_fabrication_unknown_basis(self):
		with self.assertRaises(costing.CostingError):
			costing.fabrication_cost([{"rule_name": "x", "basis": "Per Moon", "rate": 1}], None, None, {})

	def test_pick_pricing_rule_specificity(self):
		rules = [
			{"name": "general", "price_tier": "Dealer"},
			{"name": "alu", "price_tier": "Dealer", "material_type": "Aluminium"},
			{"name": "alu-win", "price_tier": "Dealer", "material_type": "Aluminium", "product_category": "Window"},
			{"name": "retail", "price_tier": "Retail"},
			{"name": "off", "price_tier": "Dealer", "material_type": "uPVC", "disabled": 1},
		]
		pick = lambda *a: (costing.pick_pricing_rule(rules, *a) or {}).get("name")
		self.assertEqual(pick("Dealer", "Aluminium", "Window"), "alu-win")
		self.assertEqual(pick("Dealer", "Aluminium", "Door"), "alu")
		self.assertEqual(pick("Dealer", "uPVC", "Window"), "general")
		self.assertEqual(pick("Retail", "Aluminium", "Window"), "retail")
		self.assertIsNone(pick("Contractor", "Aluminium", "Window"))


class TestDesignMetrics(unittest.TestCase):
	def test_metrics(self):
		m = costing.design_metrics(150, 120, ["Slide", "Slide", "Fixed", None])
		self.assertEqual(m, {"area_m2": 1.8, "perimeter_m": 5.4, "panels": 4, "panels_by_opening": {"Slide": 2, "Fixed": 1}})
		self.assertEqual(costing.design_metrics(None, None, [])["panels"], 0)


class TestSurchargeChoice(unittest.TestCase):
	def test_percent_and_amount_combined(self):
		self.assertEqual(costing.surcharges([None, {"surcharge_type": "Percent", "surcharge_percent": 5}, {"surcharge_type": "Amount", "surcharge_amount": 12.5, "surcharge_percent": 99}]), (5, 12.5))
		self.assertEqual(costing.surcharges([{"surcharge_percent": 3}]), (3, 0))

	def test_amount_added_once_per_unit(self):
		rows = [{"item_code": "P", "source": "Profile A", "amount": 100.0}]
		self.assertEqual(costing.breakdown(rows, coating_amount=12.5)["coating"], 12.5)
		self.assertEqual(costing.breakdown(rows, colour_surcharge_percent=10, coating_amount=12.5)["coating"], 22.5)
		with self.assertRaises(costing.CostingError):
			costing.breakdown(rows, coating_amount=-1)
