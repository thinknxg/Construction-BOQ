"""python -m unittest construction_boq.tests.test_product_geometry"""
import unittest
import xml.dom.minidom as minidom

from construction_boq.utils import product_drawing as d
from construction_boq.utils import product_geometry as g


def cols(*widths, rows=1):
	return [{"width": w, "cells": [{"height": None} for _ in range(rows)]} for w in widths]


class TestGeometry(unittest.TestCase):
	def test_equal_split_two_columns(self):
		L = g.build_layout(200, 150, 5, 5, cols(None, None))
		self.assertEqual([p["width"] for p in L["panels"]], [92.5, 92.5])
		self.assertEqual(L["panels"][0]["height"], 140)
		self.assertEqual(L["mullions"][0]["x"], 97.5)

	def test_manual_width_kept_and_rest_distributed(self):
		L = g.build_layout(300, 200, 5, 5, cols(100, None, None))
		self.assertEqual(L["panels"][0]["width"], 100)
		self.assertEqual([p["width"] for p in L["panels"][1:]], [90, 90])  # (290 - 10 - 100) / 2

	def test_geometry_adds_up(self):
		L = g.build_layout(250, 210, 6, 7, cols(None, 80, None, rows=3), transom=4)
		for ci in (1, 2, 3):
			col = [p for p in L["panels"] if p["column_no"] == ci]
			self.assertAlmostEqual(sum(p["height"] for p in col) + 2 * 4 + 2 * 6, 210, places=1)
		self.assertAlmostEqual(sum(c["width"] for c in L["columns"]) + 2 * 7 + 2 * 6, 250, places=1)
		self.assertEqual(len(L["transoms"]), 6)

	def test_all_manual_must_add_up(self):
		self.assertRaises(g.LayoutError, g.build_layout, 200, 100, 5, 5, cols(50, 50))
		g.build_layout(200, 100, 5, 5, cols(92.5, 92.5))

	def test_errors(self):
		self.assertRaises(g.LayoutError, g.build_layout, 0, 100, 5, 5, cols(None))
		self.assertRaises(g.LayoutError, g.build_layout, 100, 100, 5, 5, [])
		self.assertRaises(g.LayoutError, g.build_layout, 100, 100, 60, 5, cols(None))
		self.assertRaises(g.LayoutError, g.build_layout, 100, 100, 5, 5, cols(500, None))
		self.assertRaises(g.LayoutError, g.build_layout, 100, 100, 5, 5, [{"width": None, "cells": []}])


class TestDrawing(unittest.TestCase):
	def test_svg_is_valid_and_complete(self):
		L = g.build_layout(200, 150, 5, 5, [
			{"width": None, "cells": [{"height": None, "opening_type": "Sliding", "direction": "Right"}]},
			{"width": None, "cells": [{"height": 50, "opening_type": "Fixed"}, {"height": None, "opening_type": "Tilt and Turn", "direction": "Left"}]}])
		svg = d.render_svg(L, {"Sliding": "Slide", "Fixed": "Fixed", "Tilt and Turn": "Tilt Turn"}, title="Test <A&B>", code="PD-1", revision=2)
		doc = minidom.parseString(svg)  # raises on malformed XML (escaping)
		self.assertEqual(len([e for e in doc.getElementsByTagName("rect") if e.getAttribute("class") == "panel"]), 3)
		self.assertEqual(len([e for e in doc.getElementsByTagName("rect") if "mullion" in e.getAttribute("class").split()]), 1)
		self.assertIn("Rev 2", svg)
		self.assertIn("92.5 x 140", svg)

	def test_symbols(self):
		self.assertEqual(d.opening_symbol("Fixed", "", 0, 0, 10, 10), "")
		self.assertIn("polyline", d.opening_symbol("Fold", "", 0, 0, 100, 100))
		self.assertEqual(d.opening_symbol("Hinged Side", "Left", 0, 0, 100, 100).count("<line"), 2)
		self.assertEqual(d.opening_symbol("Tilt Turn", "Right", 0, 0, 100, 100).count("<line"), 4)
		# apex on the hinge side
		self.assertIn('x2="100.0"', d.opening_symbol("Hinged Side", "Right", 0, 0, 100, 100))


if __name__ == "__main__":
	unittest.main()


class TestNestedAndShaped(unittest.TestCase):
	from construction_boq.utils import product_geometry as g

	def cell(self, **kw):
		return dict({"height": None, "opening_type": "Fixed"}, **kw)

	def test_vertical_split_of_one_cell(self):
		g = self.g
		cols = [{"width": None, "cells": [self.cell(split="Vertical", children=[{"size": 30, "opening_type": "Sliding"}, {"opening_type": "Fixed"}])]}]
		L = g.build_layout(110, 100, 5, 5, cols)
		self.assertEqual([p["ref"] for p in L["panels"]], ["C1R1.1", "C1R1.2"])
		self.assertEqual([p["width"] for p in L["panels"]], [30.0, 65.0])        # 100 inner - 5 mullion = 95 = 30 + 65
		self.assertEqual(len(L["mullions"]), 1)

	def test_nested_two_levels_and_dividers(self):
		g = self.g
		kids = [{"opening_type": "Fixed"}, {"split": "Horizontal", "children": [{"size": 20}, {}]}]
		L = g.build_layout(105, 105, 5, 5, [{"width": None, "cells": [self.cell(split="Vertical", children=kids)]}])
		self.assertEqual([p["ref"] for p in L["panels"]], ["C1R1.1", "C1R1.2.1", "C1R1.2.2"])
		self.assertEqual(len(L["mullions"]), 1)
		self.assertEqual(len(L["transoms"]), 1)
		self.assertTrue(L["transoms"][0]["nested"])
		self.assertEqual(L["transoms"][0]["w"], L["panels"][1]["width"])       # nested transom is as long as its panel is wide
		area = sum(p["width"] * p["height"] for p in L["panels"])
		cover = 95 * 95 - 5 * 95 - 5 * L["panels"][1]["width"]               # inner minus mullion minus nested transom
		self.assertAlmostEqual(area, cover, 1)

	def test_split_errors(self):
		g = self.g
		with self.assertRaises(g.LayoutError):
			g.build_layout(100, 100, 5, 5, [{"width": None, "cells": [self.cell(split="Diagonal", children=[{}, {}])]}])
		with self.assertRaises(g.LayoutError):                                  # manual sizes leave no room
			g.build_layout(100, 100, 5, 5, [{"width": None, "cells": [self.cell(split="Vertical", children=[{"size": 80}, {"size": 80}])]}])

	def test_arch_top(self):
		g = self.g
		L = g.build_layout(100, 160, 5, 5, [{"width": None, "cells": [self.cell()]}], shape={"type": "Arch Top", "rise": 25, "opening_type": "Fixed"})
		self.assertEqual(L["shape"], "Arch Top")
		arch = next(p for p in L["panels"] if p["ref"] == "ARCH")
		self.assertEqual((arch["width"], arch["height"], arch["y"]), (90.0, 25.0, 5.0))
		spring = next(t for t in L["transoms"] if t.get("springing"))
		self.assertEqual((spring["y"], spring["w"]), (30.0, 90.0))
		grid = next(p for p in L["panels"] if p["ref"] == "C1R1")
		self.assertEqual((grid["y"], grid["height"]), (35.0, 120.0))             # 160 - 5 bottom frame - 35 top
		self.assertEqual(L["arch"]["rise"], 25.0)
		# chord 90, rise 25: R = 90^2/(8*25) + 12.5 = 53, segment area ~ 1589 cm2 (checked against R^2/2 * (theta - sin theta))
		self.assertAlmostEqual(L["arch"]["radius"], 53.0, 2)
		self.assertAlmostEqual(arch["net_area_cm2"], 1589.0, delta=3)
		self.assertGreater(L["arch"]["arc"], 90.0)                                # arc is longer than the chord

	def test_semicircle_and_limits(self):
		g = self.g
		m = g.arch_metrics(100, 50)
		self.assertAlmostEqual(m["radius"], 50.0, 3)
		self.assertAlmostEqual(m["angle"], 3.14159, 3)
		self.assertAlmostEqual(m["area"], 3.14159 * 50 * 50 / 2, 1)
		with self.assertRaises(g.LayoutError):
			g.arch_metrics(100, 60)                                              # taller than a semicircle
		with self.assertRaises(g.LayoutError):
			g.build_layout(100, 60, 5, 5, [{"width": None, "cells": [self.cell()]}], shape={"type": "Arch Top", "rise": 45})   # no room for the grid

	def test_move_divider(self):
		g = self.g
		self.assertEqual(g.move_divider([40, 50, 30], 0, 10), ([50.0, 40.0, 30.0], 10.0))
		self.assertEqual(g.move_divider([40, 50, 30], 1, -20), ([40.0, 30.0, 50.0], -20.0))
		self.assertEqual(g.move_divider([40, 50], 0, 100, 10), ([80.0, 10.0], 40.0))     # clamped by the minimum
		self.assertEqual(g.move_divider([40, 50], 0, -100, 10), ([10.0, 80.0], -30.0))
		with self.assertRaises(g.LayoutError):
			g.move_divider([40, 50], 1, 5)


class TestShapedDrawingAndDrag(unittest.TestCase):
	def test_arch_drawing_is_valid_svg_with_handles_and_dividers(self):
		L = g.build_layout(100, 160, 5, 5, [{"width": None, "cells": [{"height": None, "opening_type": "Hinged", "direction": "Right",
			"handle_item": "H1", "lock_item": "L1"}]}], shape={"type": "Arch Top", "rise": 25, "opening_type": "Fixed"})
		svg = d.render_svg(L, {"Hinged": "Hinged Side", "Fixed": "Fixed"}, title="Arch", frame_fill="#8b5a2b")
		doc = minidom.parseString(svg)
		self.assertEqual(len(doc.getElementsByTagName("path")), 2)                    # arched frame + arch glass
		self.assertIn('fill="#8b5a2b"', svg)
		self.assertIn('class="handle"', svg)
		self.assertIn('class="lock"', svg)
		self.assertIn('data-fixed="1"', svg)                                          # the springing transom cannot be dragged
		self.assertIn("data-k=", svg)

	def test_dividers_carry_drag_info(self):
		L = g.build_layout(200, 150, 5, 5, [{"width": None, "cells": [{"height": None}, {"height": None}]}, {"width": None, "cells": [{"height": None}]}])
		svg = d.render_svg(L)
		self.assertIn('data-kind="col" data-index="1"', svg)
		self.assertIn('data-kind="row" data-index="1" data-col="1"', svg)

	def test_plan_move_columns_rows_and_nested(self):
		kids = [{"opening_type": "Fixed"}, {"split": "Horizontal", "children": [{}, {}]}]
		L = g.build_layout(205, 150, 5, 5, [{"width": None, "cells": [{"height": None}, {"height": None}]},
			{"width": None, "cells": [{"height": None, "split": "Vertical", "children": kids}]}])
		u = g.plan_move(L, {"kind": "col", "index": 1}, 10)
		self.assertEqual(u["columns"], {1: 105.0, 2: 85.0})                           # 95 / 95 -> 105 / 85, still 190 together
		self.assertEqual(sum(u["columns"].values()), 190.0)
		u = g.plan_move(L, {"kind": "row", "index": 1, "column_no": 1}, -20)
		self.assertEqual(u["cells"], {(1, 1): 47.5, (1, 2): 87.5})
		node = next(n for n in L["nodes"] if n["ref"] == "C2R1")
		self.assertEqual(node["split"], "Vertical")
		div = next(m for m in L["mullions"] if m.get("kind") == "split")
		u = g.plan_move(L, div, 15)
		self.assertEqual(sorted(u["subpanels"]), [(2, 1, "1"), (2, 1, "2")])
		self.assertEqual(sum(u["subpanels"].values()), sum(node["sizes"]))
		nested = next(t for t in L["transoms"] if t.get("kind") == "split")
		u = g.plan_move(L, nested, 5)
		self.assertEqual(sorted(u["subpanels"]), [(2, 1, "2.1"), (2, 1, "2.2")])
		u = g.plan_move(L, {"kind": "col", "index": 1}, 1000)                         # clamped at the minimum size
		self.assertEqual(u["columns"][2], 5.0)
		with self.assertRaises(g.LayoutError):
			g.plan_move(L, {"kind": "springing"}, 3)


class TestMoreShapes(unittest.TestCase):
	COLS = [{"width": None, "cells": [{"height": None, "opening_type": "Fixed"}]}]

	def test_gable_top(self):
		L = g.build_layout(100, 160, 5, 5, self.COLS, shape={"type": "Gable Top", "rise": 30})
		self.assertEqual([p["ref"] for p in L["panels"]], ["GABLE", "C1R1"])
		sl = L["slope"]
		self.assertAlmostEqual(sl["angle_deg"], 33.69, 2)                       # atan(30 / 45)
		self.assertAlmostEqual(sl["length"], 54.083, 2)                         # hypot(45, 30): one sloping inner edge
		self.assertAlmostEqual(sl["length_outer"], 60.093, 2)                   # 50 / cos(angle)
		self.assertEqual(L["outline"]["points"][2], [50.0, 0.0])                # apex touches the top of the box
		self.assertAlmostEqual(L["outline_area_cm2"], 100 * 160 - 2 * 0.5 * 50 * 50 * 30 / 45, 1)
		wedge = L["panels"][0]
		self.assertEqual(wedge["net_area_cm2"], 1350.0)                         # 90 x 30 / 2
		self.assertEqual(len(wedge["polygon"]), 3)
		grid = L["panels"][1]
		self.assertAlmostEqual(grid["y"], 5 / (45 / 54.083) + 30 + 5, 1)         # apex offset + rise + springing transom
		self.assertEqual(round(grid["y"] + grid["height"], 2), 155.0)

	def test_raked_top_both_sides(self):
		left = g.build_layout(100, 160, 5, 5, self.COLS, shape={"type": "Raked Top", "rise": 30, "side": "Left"})
		right = g.build_layout(100, 160, 5, 5, self.COLS, shape={"type": "Raked Top", "rise": 30, "side": "Right"})
		self.assertAlmostEqual(left["slope"]["length"], 94.868, 2)              # hypot(90, 30)
		self.assertAlmostEqual(left["slope"]["angle_deg"], 18.435, 2)
		self.assertEqual(left["outline"]["points"][1], [0.0, 0.0])              # high side at the left
		self.assertEqual(right["outline"]["points"][2], [100.0, 0.0])
		xs = sorted(p[0] for p in left["panels"][0]["polygon"])
		self.assertEqual(xs[0], 5.0)
		self.assertAlmostEqual(left["outline_area_cm2"], 100 * 160 - 100 * (100 * 30 / 90) / 2, 1)
		self.assertEqual(left["outline_area_cm2"], right["outline_area_cm2"])

	def test_round_is_one_panel_in_a_ring(self):
		L = g.build_layout(100, 100, 5, 5, [], shape={"type": "Round", "opening_type": "Fixed"})
		self.assertEqual([p["ref"] for p in L["panels"]], ["ROUND"])
		self.assertEqual((L["mullions"], L["transoms"], L["columns"]), ([], [], []))
		self.assertAlmostEqual(L["ellipse"]["outer"], 314.159, 2)               # pi * 100
		self.assertAlmostEqual(L["ellipse"]["inner"], 282.743, 2)               # pi * 90
		self.assertAlmostEqual(L["panels"][0]["net_area_cm2"], 6361.73, 1)
		oval = g.build_layout(100, 160, 5, 5, [], shape={"type": "Round"})
		self.assertAlmostEqual(oval["ellipse"]["outer"], g.ellipse_perimeter(50, 80), 3)
		self.assertGreater(oval["ellipse"]["outer"], 2 * (100 + 160) * 0.78)

	def test_errors(self):
		with self.assertRaises(g.LayoutError):
			g.build_layout(100, 160, 5, 5, self.COLS, shape={"type": "Gable Top", "rise": 0})
		with self.assertRaises(g.LayoutError):
			g.build_layout(100, 60, 5, 5, self.COLS, shape={"type": "Raked Top", "rise": 50})   # no room for the grid
		with self.assertRaises(g.LayoutError):
			g.build_layout(100, 160, 5, 5, self.COLS, shape={"type": "Hexagon"})
		with self.assertRaises(g.LayoutError):
			g.build_layout(100, 160, 5, 5, [], shape={"type": "Gable Top", "rise": 20})        # still needs a grid below the gable

	def test_drawing_of_every_shape_is_valid_svg(self):
		for shape in ({"type": "Gable Top", "rise": 30}, {"type": "Raked Top", "rise": 30, "side": "Right"}, {"type": "Round"}, {"type": "Arch Top", "rise": 25}):
			cols = [] if shape["type"] == "Round" else self.COLS
			svg = d.render_svg(g.build_layout(100, 160, 5, 5, cols, shape=dict(shape, opening_type="Fixed")), {"Fixed": "Fixed"}, frame_fill="#445566")
			doc = minidom.parseString(svg)
			tags = {t for t in ("polygon", "ellipse", "path") if doc.getElementsByTagName(t)}
			self.assertTrue(tags, shape)
