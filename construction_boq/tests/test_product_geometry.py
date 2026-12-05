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
		self.assertEqual(len([e for e in doc.getElementsByTagName("rect") if e.getAttribute("class") == "mullion"]), 1)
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
