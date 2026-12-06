"""Engineering core + formula safety. Rules below are TEST DATA, not real manufacturer data.
	python -m unittest construction_boq.tests.test_engineering"""
import unittest

from construction_boq.utils import engineering_core as ec
from construction_boq.utils import formula as fm
from construction_boq.utils import product_geometry as g

PARAMS = {"OV": 20, "SD": 30}
RULES = [
	{"scope": "Product", "component_type": "Outer Frame", "piece": "Frame top/bottom", "profile": "FR-1", "qty_formula": "2", "length_formula": "W", "angle_1": 45, "angle_2": 45, "joint_type": "Mitre"},
	{"scope": "Product", "component_type": "Outer Frame", "piece": "Frame sides", "profile": "FR-1", "qty_formula": "2", "length_formula": "H", "angle_1": 45, "angle_2": 45, "joint_type": "Mitre"},
	{"scope": "Mullion", "component_type": "Mullion", "piece": "Mullion", "profile": "MU-1", "qty_formula": "1", "length_formula": "IH", "joint_type": "Butt"},
	{"scope": "Transom", "component_type": "Transom", "piece": "Transom", "profile": "MU-1", "qty_formula": "1", "length_formula": "CW", "joint_type": "Butt"},
	{"scope": "Panel", "opening_type": "Sliding", "component_type": "Sash", "piece": "Sash top/bottom", "profile": "SA-1", "qty_formula": "2", "length_formula": "PW + 2*OV", "angle_1": 90, "angle_2": 90, "joint_type": "Butt"},
	{"scope": "Panel", "opening_type": "Sliding", "component_type": "Sash", "piece": "Sash sides", "profile": "SA-2", "qty_formula": "2", "length_formula": "PH - SD", "joint_type": "Butt"},
]


def layout():
	return g.build_layout(200, 150, 5, 5, [
		{"width": None, "cells": [{"height": None, "opening_type": "Sliding", "glass_type": "G6"}]},
		{"width": None, "cells": [{"height": 50, "opening_type": "Fixed", "glass_type": "G6"}, {"height": None, "opening_type": "Sliding", "glass_type": "G6"}]}])


class TestFormula(unittest.TestCase):
	def test_arithmetic(self):
		self.assertEqual(fm.evaluate("(W - 2*F) / 2 + max(1, 2)", {"W": 1000, "F": 50}), 452)

	def test_rejects_code(self):
		for bad in ("__import__('os').system('x')", "W.__class__", "open('f')", "[1,2]", "'a'*3", "W if 1 else 2", "lambda: 1", "W; W", "(1).real", "True"):
			with self.assertRaises(fm.FormulaError, msg=bad):
				fm.evaluate(bad, {"W": 1})

	def test_unknown_and_empty_and_huge(self):
		self.assertRaises(fm.FormulaError, fm.evaluate, "X + 1", {"W": 1})
		self.assertRaises(fm.FormulaError, fm.evaluate, "", {})
		self.assertRaises(fm.FormulaError, fm.evaluate, "9**99", {})
		self.assertRaises(fm.FormulaError, fm.evaluate, "1/0", {})

	def test_validate(self):
		fm.validate("W - 2*F", {"W", "F"})
		self.assertRaises(fm.FormulaError, fm.validate, "W - Z", {"W"})


class TestCuttingList(unittest.TestCase):
	def rows(self):
		return {(r["profile"], r["piece"]): r for r in ec.cutting_list(layout(), RULES, PARAMS)}

	def test_frame_pieces_use_system_rules(self):
		r = self.rows()
		self.assertEqual((r[("FR-1", "Frame top/bottom")]["length_mm"], r[("FR-1", "Frame top/bottom")]["qty"]), (2000, 2))
		self.assertEqual((r[("FR-1", "Frame sides")]["length_mm"], r[("FR-1", "Frame sides")]["qty"]), (1500, 2))
		self.assertEqual((r[("FR-1", "Frame sides")]["angle_1"], r[("FR-1", "Frame sides")]["joint_type"]), (45, "Mitre"))

	def test_mullion_and_transom(self):
		rows = ec.cutting_list(layout(), RULES, PARAMS)
		mu = [r for r in rows if r["profile"] == "MU-1"]
		self.assertEqual(sorted((r["piece"], r["length_mm"], r["qty"]) for r in mu), [("Mullion", 1400.0, 1), ("Transom", 925.0, 1)])

	def test_panel_rules_follow_opening_type_and_group(self):
		r = self.rows()
		# sliding panels: C1R1 (925 x 1400) and C2R2 (925 x 850): top/bottom 925+40 for both -> qty 4
		self.assertEqual((r[("SA-1", "Sash top/bottom")]["length_mm"], r[("SA-1", "Sash top/bottom")]["qty"]), (965.0, 4))
		sides = sorted((x["length_mm"], x["qty"]) for x in ec.cutting_list(layout(), RULES, PARAMS) if x["profile"] == "SA-2")
		self.assertEqual(sides, [(820.0, 2), (1370.0, 2)])  # 850-30, 1400-30

	def test_non_positive_length_and_fractional_qty_rejected(self):
		bad = [dict(RULES[0], length_formula="W - 5000")]
		self.assertRaises(ec.EngineeringError, ec.cutting_list, layout(), bad, PARAMS)
		self.assertRaises(ec.EngineeringError, ec.cutting_list, layout(), [dict(RULES[0], qty_formula="1.5")], PARAMS)

	def test_zero_qty_rows_skipped(self):
		self.assertEqual(ec.cutting_list(layout(), [dict(RULES[0], qty_formula="0")], PARAMS), [])

	def test_different_systems_give_different_lengths(self):
		other = [dict(RULES[1], length_formula="H - 2*F")]
		a = ec.cutting_list(layout(), [RULES[1]], PARAMS)[0]["length_mm"]
		b = ec.cutting_list(layout(), other, PARAMS)[0]["length_mm"]
		self.assertEqual((a, b), (1500, 1400))


class TestGlassHardwareConsumption(unittest.TestCase):
	def test_glass_per_panel_with_system_formula(self):
		gl = ec.glass_list(layout(), "PW - 2*SD", "PH - 2*SD", PARAMS)
		self.assertEqual(len(gl), 3)
		first = gl[0]
		self.assertEqual((first["ref"], first["width_mm"], first["height_mm"]), ("C1R1", 865.0, 1340.0))
		self.assertAlmostEqual(first["area_m2"], 1.1591, places=4)

	def test_glass_overrides_per_opening_and_glass_type(self):
		base = ec.glass_list(layout(), "PW", "PH", PARAMS)
		ov = [{"opening_type": "Sliding", "glass_type": None, "width_formula": "PW - 10", "height_formula": "PH - 20"},
			{"opening_type": None, "glass_type": "G6", "width_formula": "PW - 4", "height_formula": "PH - 4"}]
		gl = ec.glass_list(layout(), "PW", "PH", PARAMS, ov)
		for b, g in zip(base, gl):
			if g["opening_type"] == "Sliding":     # opening-only row (score 2) beats the glass-only row (score 1)
				self.assertEqual((g["width_mm"], g["height_mm"]), (b["width_mm"] - 10, b["height_mm"] - 20))
			else:                                   # Fixed panel: only the G6 row applies
				self.assertEqual((g["width_mm"], g["height_mm"]), (b["width_mm"] - 4, b["height_mm"] - 4))

	def test_pick_glass_formula_specificity(self):
		ov = [{"opening_type": "Slide", "glass_type": "IGU", "width_formula": "a", "height_formula": "b"},
			{"opening_type": "Slide", "glass_type": None, "width_formula": "c", "height_formula": "d"},
			{"opening_type": None, "glass_type": "IGU", "width_formula": "e", "height_formula": "f"}]
		pick = lambda o, g: ec.pick_glass_formula(ov, o, g, "dw", "dh")
		self.assertEqual(pick("Slide", "IGU"), ("a", "b"))
		self.assertEqual(pick("Slide", "6mm"), ("c", "d"))
		self.assertEqual(pick("Fixed", "IGU"), ("e", "f"))
		self.assertEqual(pick("Fixed", "6mm"), ("dw", "dh"))
		self.assertEqual(ec.pick_glass_formula(None, "Slide", None, "dw", "dh"), ("dw", "dh"))

	def test_glass_default_is_clear_opening(self):
		self.assertEqual(ec.glass_list(layout(), None, None)[0]["width_mm"], 925.0)

	def test_glass_too_small_rejected(self):
		self.assertRaises(ec.EngineeringError, ec.glass_list, layout(), "PW - 2000", "PH", PARAMS)

	def test_hardware_by_opening(self):
		sets = [{"opening_type": "Sliding", "items": [{"item_code": "ROLLER", "qty_formula": "2"}, {"item_code": "LOCK", "qty_formula": "1"}]},
			{"opening_type": "Fixed", "items": [{"item_code": "CLIP", "qty_formula": "NP"}]}]
		rows = {r["item_code"]: r["qty"] for r in ec.hardware_list(layout(), sets)}
		self.assertEqual(rows, {"ROLLER": 4, "LOCK": 2, "CLIP": 3})

	def test_consumption(self):
		cut = [{"profile": "P", "qty": 2, "length_mm": 2000}, {"profile": "P", "qty": 2, "length_mm": 1500}]
		c = ec.consumption(cut, {"P": {"stock_length": 6, "saw_kerf_mm": 3, "cutting_allowance_mm": 2, "waste_factor_percent": 5}})[0]
		self.assertEqual((c["pieces"], c["cut_length_m"], c["kerf_allowance_m"]), (4, 7.0, 0.02))
		self.assertEqual((c["required_m"], c["bars"]), (7.371, 2))  # 7.02 * 1.05

	def test_scale(self):
		self.assertEqual(ec.scale([{"qty": 2}], 5), [{"qty": 10}])


if __name__ == "__main__":
	unittest.main()


class TestNestedAndShaped(unittest.TestCase):
	def nested(self):
		kids = [{"opening_type": "Sliding", "glass_type": "G6"}, {"split": "Horizontal", "children": [{"size": 20, "opening_type": "Fixed", "glass_type": "G6"}, {"opening_type": "Fixed", "glass_type": "G6"}]}]
		return g.build_layout(105, 105, 5, 5, [{"width": None, "cells": [{"height": None, "split": "Vertical", "children": kids}]}])

	def arch(self):
		return g.build_layout(100, 160, 5, 5, [{"width": None, "cells": [{"height": None, "opening_type": "Fixed", "glass_type": "G6"}]}],
			shape={"type": "Arch Top", "rise": 25, "opening_type": "Fixed", "glass_type": "G6"})

	def test_mullion_length_variable_and_refs(self):
		rules = [{"scope": "Mullion", "piece": "Mull", "profile": "MU-1", "qty_formula": "1", "length_formula": "ML"}]
		cut = ec.cutting_list(self.nested(), rules, PARAMS)
		self.assertEqual(cut[0]["length_mm"], 950.0)                     # the one mullion splits the whole 95 cm grid
		glass = ec.glass_list(self.nested(), "PW", "PH", PARAMS)
		self.assertEqual([r["ref"] for r in glass], ["C1R1.1", "C1R1.2.1", "C1R1.2.2"])

	def test_nested_transom_is_as_long_as_its_panel(self):
		L = self.nested()
		rules = [{"scope": "Transom", "piece": "T", "profile": "MU-1", "qty_formula": "1", "length_formula": "CW"}]
		cut = ec.cutting_list(L, rules, PARAMS)
		self.assertEqual(cut[0]["length_mm"], L["panels"][1]["width"] * 10)

	def test_arch_variables_and_frame_shape_filter(self):
		L = self.arch()
		rules = [
			{"scope": "Product", "piece": "Top straight", "profile": "FR-1", "qty_formula": "1", "length_formula": "W", "frame_shape": "Rectangle"},
			{"scope": "Product", "piece": "Top arc", "profile": "FR-1", "qty_formula": "1", "length_formula": "ARCO", "frame_shape": "Arch Top"},
			{"scope": "Product", "piece": "Sides", "profile": "FR-1", "qty_formula": "2", "length_formula": "H - RISE"}]
		cut = {r["piece"]: r for r in ec.cutting_list(L, rules, PARAMS)}
		self.assertEqual(set(cut), {"Top arc", "Sides"})                   # the Rectangle-only rule is skipped
		self.assertAlmostEqual(cut["Top arc"]["length_mm"], L["arch"]["arc_outer"] * 10, 1)
		self.assertGreater(cut["Top arc"]["length_mm"], 900)
		self.assertEqual(cut["Sides"]["length_mm"], 1350.0)
		rect = g.build_layout(100, 160, 5, 5, [{"width": None, "cells": [{"height": None}]}])
		self.assertEqual({r["piece"] for r in ec.cutting_list(rect, rules, PARAMS)}, {"Top straight", "Sides"})
		self.assertIn("ARCO", ec.allowed_names("Product", {}))

	def test_arch_glass_is_ordered_by_bounding_area(self):
		glass = {r["ref"]: r for r in ec.glass_list(self.arch(), "PW", "PH", PARAMS)}
		a = glass["ARCH"]
		self.assertEqual((a["width_mm"], a["height_mm"], a["area_m2"]), (900.0, 250.0, 0.225))
		self.assertAlmostEqual(a["net_area_m2"], 0.1589, 3)
		self.assertNotIn("net_area_m2", glass["C1R1"])

	def test_hardware_override_handle_and_lock(self):
		L = layout()
		sets = [{"name": "HS-SLIDE", "opening_type": "Sliding", "items": [{"item_code": "ROLLER", "qty_formula": "2"}]},
			{"name": "HS-HEAVY", "opening_type": "Sliding", "items": [{"item_code": "ROLLER-HD", "qty_formula": "4"}]}]
		# C1R1 uses HS-HEAVY (named), the other sliding panel the set for its opening type
		L2 = layout()
		for p in L2["panels"]:
			if p["ref"] == "C1R1":
				p["hardware_set"] = "HS-HEAVY"
				p["handle_item"], p["handle_position"], p["lock_item"] = "HANDLE-A", "Left", "LOCK-A"
		out = {r["item_code"]: r for r in ec.hardware_list(L2, sets[:1] + [dict(sets[1], opening_type="Pivot")], PARAMS)}
		self.assertEqual(out["ROLLER-HD"]["qty"], 4)                        # C1R1 only
		self.assertEqual(out["ROLLER"]["qty"], 2)                           # C2R2 (the other sliding panel)
		self.assertEqual(out["HANDLE-A"]["refs"], "C1R1 (handle, left)")
		self.assertEqual(out["LOCK-A"]["qty"], 1)
		L3 = layout()
		L3["panels"][0]["hardware_set"] = "NOPE"
		with self.assertRaises(ec.EngineeringError):
			ec.hardware_list(L3, sets, PARAMS)


class TestSlopeAndRound(unittest.TestCase):
	COLS = [{"width": None, "cells": [{"height": None, "opening_type": "Fixed", "glass_type": "G6"}]}]

	def test_slope_variables_and_shape_rules(self):
		L = g.build_layout(100, 160, 5, 5, self.COLS, shape={"type": "Gable Top", "rise": 30, "opening_type": "Fixed", "glass_type": "G6"})
		rules = [{"scope": "Product", "piece": "Eave", "profile": "FR-1", "qty_formula": "2", "length_formula": "SLOPEO", "angle_1": 45, "frame_shape": "Gable Top"},
			{"scope": "Product", "piece": "Top", "profile": "FR-1", "qty_formula": "1", "length_formula": "W", "frame_shape": "Rectangle"},
			{"scope": "Product", "piece": "Pitch", "profile": "FR-1", "qty_formula": "1", "length_formula": "SANG * 10"}]
		cut = {r["piece"]: r for r in ec.cutting_list(L, rules, PARAMS)}
		self.assertEqual(set(cut), {"Eave", "Pitch"})
		self.assertAlmostEqual(cut["Eave"]["length_mm"], 600.9, 1)
		self.assertEqual(cut["Eave"]["qty"], 2)
		self.assertAlmostEqual(cut["Pitch"]["length_mm"], 336.9, 1)
		glass = {r["ref"]: r for r in ec.glass_list(L, "PW", "PH", PARAMS)}
		self.assertEqual((glass["GABLE"]["width_mm"], glass["GABLE"]["height_mm"], glass["GABLE"]["area_m2"]), (900.0, 300.0, 0.27))
		self.assertAlmostEqual(glass["GABLE"]["net_area_m2"], 0.135, 4)             # half of the bounding rectangle

	def test_round_variables_and_glass(self):
		L = g.build_layout(100, 100, 5, 5, [], shape={"type": "Round", "opening_type": "Fixed", "glass_type": "G6"})
		rules = [{"scope": "Product", "piece": "Ring", "profile": "FR-1", "qty_formula": "1", "length_formula": "ELLO", "frame_shape": "Round"}]
		self.assertAlmostEqual(ec.cutting_list(L, rules, PARAMS)[0]["length_mm"], 3141.6, 1)
		glass = ec.glass_list(L, "PW", "PH", PARAMS)
		self.assertEqual(len(glass), 1)
		self.assertAlmostEqual(glass[0]["net_area_m2"], 0.6362, 3)
		self.assertEqual(ec.hardware_list(L, [], PARAMS), [])
		self.assertTrue({"SLOPE", "SLOPEO", "SANG", "ELLO", "ELLI"} <= ec.allowed_names("Product", {}))
