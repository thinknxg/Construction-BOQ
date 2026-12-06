"""Glass build-up, edge processing, beading and gasket rules. Rule data below is TEST DATA, not manufacturer data."""
import unittest

from construction_boq.utils import engineering_core as ec
from construction_boq.utils import glazing as gz
from construction_boq.utils import product_geometry as g

COLS = [{"width": None, "cells": [{"height": None, "opening_type": "Fixed", "glass_type": "IGU"}]},
	{"width": None, "cells": [{"height": None, "opening_type": "Sliding", "glass_type": "G6"}]}]
IGU = {"layers": [{"layer_type": "Pane", "glass_type": "G6"}, {"layer_type": "Spacer", "item": "SPC-12", "inset_mm": 5},
	{"layer_type": "Pane", "glass_type": "G6"}], "edge_process": "SEAM"}
EDGES = {"SEAM": {"edges": "All Edges", "rate_per_m": 2.0, "item": "SRV-EDGE"}, "GRIND": {"edges": "Width Edges", "rate_per_m": 5.0, "item": None}}


def glass_rows(types=("IGU", "G6")):
	L = g.build_layout(200, 150, 5, 5, COLS)
	rows = ec.glass_list(L, "PW - 20", "PH - 20")
	return L, rows


class TestBuildUp(unittest.TestCase):
	def test_igu_expands_into_two_panes_spacer_and_edges(self):
		_L, rows = glass_rows()
		igu = [r for r in rows if r["glass_type"] == "IGU"][0]
		r = gz.build(rows, {"IGU": IGU}, EDGES)
		panes = [p for p in r["panes"] if p["unit"] == "IGU"]
		self.assertEqual((len(panes), panes[0]["glass_type"], panes[0]["qty"]), (1, "G6", 2))     # same size merged: 2 panes of G6
		self.assertEqual(panes[0]["area_m2"], round(igu["area_m2"] * 2, 4))
		sp = r["spacers"][0]
		self.assertEqual((sp["item"], sp["width_mm"], sp["height_mm"]), ("SPC-12", igu["width_mm"] - 10, igu["height_mm"] - 10))
		self.assertAlmostEqual(sp["length_m"], 2 * (sp["width_mm"] + sp["height_mm"]) / 1000, 3)
		edge = r["edges"][0]
		self.assertEqual(edge["edge_process"], "SEAM")
		self.assertAlmostEqual(edge["length_m"], 2 * 2 * (igu["width_mm"] + igu["height_mm"]) / 1000, 3)   # two panes, all four edges
		self.assertAlmostEqual(edge["cost"], edge["length_m"] * 2, 2)

	def test_plain_glass_is_one_pane_and_pane_edge_process_wins(self):
		_L, rows = glass_rows()
		r = gz.build(rows, {"IGU": IGU, "G6": {"edge_process": "GRIND"}}, EDGES)
		by = {e["edge_process"]: e for e in r["edges"]}
		self.assertEqual(set(by), {"GRIND"})                       # every G6 pane (plain or inside the IGU) uses its own process
		sliding = [x for x in rows if x["glass_type"] == "G6"][0]
		igu = [x for x in rows if x["glass_type"] == "IGU"][0]
		self.assertAlmostEqual(by["GRIND"]["length_m"], 2 * sliding["width_mm"] / 1000 + 2 * 2 * igu["width_mm"] / 1000, 3)
		self.assertEqual(r["interlayers"], [])

	def test_laminated_film(self):
		_L, rows = glass_rows()
		lam = {"layers": [{"layer_type": "Pane", "glass_type": "G6"}, {"layer_type": "Interlayer", "item": "PVB"}, {"layer_type": "Pane", "glass_type": "G6"}]}
		r = gz.build(rows, {"IGU": lam}, {})
		igu = [x for x in rows if x["glass_type"] == "IGU"][0]
		self.assertEqual(r["interlayers"][0]["area_m2"], igu["area_m2"])
		self.assertEqual(r["spacers"], [])

	def test_spacer_too_big_for_the_glass(self):
		_L, rows = glass_rows()
		bad = {"layers": [{"layer_type": "Pane", "glass_type": "G6"}, {"layer_type": "Spacer", "item": "S", "inset_mm": 5000}, {"layer_type": "Pane", "glass_type": "G6"}]}
		with self.assertRaises(gz.GlazingError):
			gz.build(rows, {"IGU": bad}, {})

	def test_shaped_glass_is_marked_approximate(self):
		L = g.build_layout(100, 160, 5, 5, [{"width": None, "cells": [{"height": None, "opening_type": "Fixed", "glass_type": "G6"}]}],
			shape={"type": "Arch Top", "rise": 25, "opening_type": "Fixed", "glass_type": "G6"})
		r = gz.build(ec.glass_list(L, "PW", "PH"), {"G6": {"edge_process": "SEAM"}}, EDGES)
		self.assertEqual({p["approx"] for p in r["panes"]}, {0, 1})
		self.assertTrue(any(e["approx"] for e in r["edges"]))

	def test_scale_merge_flat(self):
		_L, rows = glass_rows()
		r = gz.build(rows, {"IGU": IGU}, EDGES)
		x3 = gz.scale(r, 3)
		self.assertEqual(x3["panes"][0]["qty"], r["panes"][0]["qty"] * 3)
		both = gz.merge(gz.concat([r, r]))
		self.assertEqual(sum(p["qty"] for p in both["panes"]), 2 * sum(p["qty"] for p in r["panes"]))
		self.assertEqual(len(both["spacers"]), len(r["spacers"]))
		cats = {x["category"] for x in gz.flat_rows(r, [{"item_code": "GK", "length_m": 1, "pieces": 4}])}
		self.assertEqual(cats, {"Pane", "Spacer", "Edge processing", "Gasket"})

	def test_layer_validation(self):
		look = lambda n: {"has_layers": n == "NEST"} if n != "MISSING" else None
		ok = [{"layer_type": "Pane", "glass_type": "G6", "thickness_mm": 6}, {"layer_type": "Spacer", "item": "S", "thickness_mm": 12},
			{"layer_type": "Pane", "glass_type": "G6", "thickness_mm": 6}]
		self.assertEqual(gz.validate_layers(ok, "X", look), 24)
		for bad in ([ok[0]], [dict(ok[0], glass_type="X")] + ok[1:], [dict(ok[0], glass_type="NEST")] + ok[1:], [dict(ok[0], glass_type="MISSING")] + ok[1:],
				[ok[0], {"layer_type": "Spacer", "thickness_mm": 12}, ok[2]], [ok[0], dict(ok[1], layer_type="Foam"), ok[2]], [ok[0], dict(ok[1], thickness_mm=-1), ok[2]]):
			with self.assertRaises(gz.GlazingError):
				gz.validate_layers(bad, "X", look)
		self.assertEqual(gz.validate_layers([], "X", look), 0)


class TestGlazingRules(unittest.TestCase):
	BEAD = {"rule_type": "Beading", "piece": "Glass bead", "profile": "BD-1", "sides": "All Sides", "adjust_mm": 4, "angle_1": 45, "angle_2": 45, "joint_type": "Mitre"}
	GASKET = {"rule_type": "Gasket", "item": "GK-1", "piece": "Glazing gasket", "sides": "All Sides", "multiplier": 2, "waste_percent": 5}

	def test_beading_follows_the_glass_size(self):
		L, rows = glass_rows()
		cut, gk, skipped = ec.glazing_rules(L, rows, [self.BEAD])
		self.assertEqual((gk, skipped), ([], []))
		self.assertEqual(sum(r["qty"] for r in cut), 8)                      # 4 pieces x 2 panels
		w = rows[0]["width_mm"] + 4
		self.assertIn(w, [r["length_mm"] for r in cut])
		self.assertEqual(cut[0]["component_type"], "Beading")

	def test_beading_only_for_one_opening_and_multiplier(self):
		L, rows = glass_rows()
		cut, _gk, _s = ec.glazing_rules(L, rows, [dict(self.BEAD, opening_type="Sliding", sides="Height Sides", multiplier=2)])
		self.assertEqual(sum(r["qty"] for r in cut), 4)                      # 2 pieces x multiplier 2, one sliding panel
		with self.assertRaises(ec.EngineeringError):
			ec.glazing_rules(L, rows, [dict(self.BEAD, multiplier=1.5)])

	def test_gasket_length(self):
		L, rows = glass_rows()
		_c, gk, _s = ec.glazing_rules(L, rows, [self.GASKET])
		per = sum(2 * (r["width_mm"] + r["height_mm"]) for r in rows) / 1000.0
		self.assertAlmostEqual(gk[0]["length_m"], per * 2 * 1.05, 2)
		self.assertEqual(gk[0]["pieces"], 16)                                # 4 sides x 2 panels x multiplier 2
		self.assertEqual(ec.scale_gaskets(gk, 3)[0]["pieces"], 48)
		self.assertAlmostEqual(ec.merge_gaskets(gk + gk)[0]["length_m"], gk[0]["length_m"] * 2, 3)

	def test_frame_shape_filter_and_shaped_panels_skipped(self):
		L = g.build_layout(100, 160, 5, 5, [{"width": None, "cells": [{"height": None, "opening_type": "Fixed", "glass_type": "G6"}]}],
			shape={"type": "Arch Top", "rise": 25, "opening_type": "Fixed", "glass_type": "G6"})
		rows = ec.glass_list(L, "PW", "PH")
		cut, _gk, skipped = ec.glazing_rules(L, rows, [dict(self.BEAD, frame_shape="Arch Top")])
		self.assertEqual(skipped, ["ARCH"])
		self.assertEqual(sum(r["qty"] for r in cut), 4)                      # only the rectangular panel
		cut, _gk, skipped = ec.glazing_rules(L, rows, [dict(self.BEAD, frame_shape="Rectangle")])
		self.assertEqual((cut, skipped), ([], []))

	def test_bad_rules(self):
		L, rows = glass_rows()
		for bad in ({"rule_type": "Sealant"}, dict(self.BEAD, sides="Left"), dict(self.BEAD, adjust_mm=-99999), dict(self.GASKET, multiplier=0)):
			with self.assertRaises(ec.EngineeringError):
				ec.glazing_rules(L, rows, [bad])

	def test_glass_size_variables_in_cutting_rules(self):
		L, rows = glass_rows()
		rule = {"scope": "Panel", "piece": "Bead", "profile": "BD-1", "qty_formula": "2", "length_formula": "GW + 10"}
		cut = ec.cutting_list(L, [rule], None, ec.glass_by_ref(rows))
		self.assertEqual({r["length_mm"] for r in cut}, {r["width_mm"] + 10 for r in rows})
		self.assertEqual(sum(r["qty"] for r in cut), 4)
		with self.assertRaises(Exception):
			ec.cutting_list(L, [rule], None)                                 # GW needs the glass sizes
		self.assertTrue({"GW", "GH"} <= ec.allowed_names("Panel", {}) and not {"GW", "GH"} & ec.allowed_names("Glass", {}))

	def test_merge_cutting(self):
		a = [{"profile": "P", "piece": "x", "component_type": "Outer Frame", "length_mm": 100.0, "qty": 2, "refs": "A"}]
		b = [{"profile": "P", "piece": "x", "component_type": "Outer Frame", "length_mm": 100.0, "qty": 4, "refs": "B"},
			{"profile": "P", "piece": "y", "component_type": "Beading", "length_mm": 50.0, "qty": 1, "refs": "B"}]
		m = ec.merge_cutting(a, b)
		self.assertEqual([(r["piece"], r["qty"]) for r in m], [("x", 6), ("y", 1)])


if __name__ == "__main__":
	unittest.main()


class TestBomWithBuildUp(unittest.TestCase):
	def test_igu_buys_panes_spacer_film_edge_and_gasket(self):
		from construction_boq.utils import bom_builder as bb
		_L, rows = glass_rows()
		build = gz.build(rows, {"IGU": IGU}, EDGES)
		eng = {"consumption": [], "glass": rows, "hardware": [], "glazing": build,
			"gaskets": [{"item_code": "GK-1", "length_m": 12.5, "pieces": 8, "refs": ""}]}
		uoms = {"SPC-12": "Meter", "SRV-EDGE": "Meter", "GK-1": "Meter"}
		out, problems = bb.build_items(eng, {}, {"G6": {"item": "GL-6", "stock_uom": "Square Meter", "wastage_percent": 0}}, uoms)
		self.assertEqual(problems, [])
		by = {r["item_code"]: r["qty"] for r in out}
		self.assertEqual(set(by), {"GL-6", "SPC-12", "SRV-EDGE", "GK-1"})
		self.assertAlmostEqual(by["GL-6"], sum(p["area_m2"] for p in build["panes"]), 3)      # panes of the IGU plus the plain sliding glass
		self.assertEqual(by["GK-1"], 12.5)

	def test_problems_are_listed_not_guessed(self):
		from construction_boq.utils import bom_builder as bb
		eng = {"consumption": [], "glass": [], "hardware": [], "glazing": {"panes": [], "interlayers": [{"item": "PVB", "area_m2": 2.0}],
			"spacers": [{"item": "SPC", "length_m": 3.0}], "edges": []}, "gaskets": [{"item_code": "GK", "length_m": 4.0}]}
		_rows, problems = bb.build_items(eng, {}, {}, {"PVB": "Nos", "SPC": "Nos", "GK": "Nos"})
		self.assertEqual(len(problems), 3)

	def test_old_style_input_without_glazing_still_works(self):
		from construction_boq.utils import bom_builder as bb
		out, problems = bb.build_items({"consumption": [], "glass": [{"glass_type": "G6", "area_m2": 2.0, "qty": 1}], "hardware": []}, {},
			{"G6": {"item": "GL", "stock_uom": "Sqm", "wastage_percent": 10}}, {})
		self.assertEqual((problems, out[0]["qty"]), ([], 2.2))


class TestBomHelpers(unittest.TestCase):
	def test_names_and_extra_items(self):
		from construction_boq.utils import bom_builder as bb
		eng = {"glass": [{"glass_type": "IGU"}], "glazing": {"panes": [{"glass_type": "G6"}], "spacers": [{"item": "S"}], "interlayers": [], "edges": [{"item": None}, {"item": "E"}]},
			"gaskets": [{"item_code": "GK"}]}
		self.assertEqual(bb.glass_type_names(eng), {"G6"})
		self.assertEqual(sorted(bb.extra_items(eng)), ["E", "GK", "S"])
		self.assertEqual(bb.glass_type_names({"glass": [{"glass_type": "IGU"}]}), {"IGU"})
