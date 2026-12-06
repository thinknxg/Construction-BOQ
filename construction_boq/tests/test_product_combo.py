import unittest
from xml.dom import minidom

from construction_boq.utils import engineering_core as ec
from construction_boq.utils import product_combo as pc
from construction_boq.utils import product_drawing as d
from construction_boq.utils import product_geometry as g


def part(name, w, h, repeat=1):
	return {"design": name, "width": w, "height": h, "repeat": repeat}


class TestCombination(unittest.TestCase):
	def test_horizontal_is_bottom_aligned_and_summed(self):
		a = pc.arrange([part("A", 100, 150), part("B", 80, 120)], "Horizontal", 6)
		self.assertEqual((a["width"], a["height"]), (186.0, 150.0))
		self.assertEqual([(i["x"], i["y"]) for i in a["items"]], [(0.0, 0.0), (106.0, 30.0)])      # B stands on the same sill
		c = a["couplers"][0]
		self.assertEqual((c["x"], c["length"], c["y"]), (100.0, 120.0, 30.0))                    # as long as the shorter neighbour

	def test_vertical_and_repeat(self):
		a = pc.arrange([part("A", 100, 100, 3)], "Horizontal", 5)
		self.assertEqual((a["width"], len(a["items"]), len(a["couplers"])), (310.0, 3, 2))
		v = pc.arrange([part("A", 100, 100), part("B", 60, 50)], "Vertical", 4)
		self.assertEqual((v["width"], v["height"]), (100.0, 154.0))
		self.assertEqual((v["couplers"][0]["w"], v["couplers"][0]["y"]), (60.0, 100.0))

	def test_errors(self):
		with self.assertRaises(pc.ComboError):
			pc.arrange([part("A", 100, 100)], "Horizontal", 5)                                   # one unit is not a combination
		with self.assertRaises(pc.ComboError):
			pc.arrange([part("A", 0, 100), part("B", 1, 1)], "Horizontal", 5)
		with self.assertRaises(pc.ComboError):
			pc.arrange([part("A", 10, 10), part("B", 1, 1)], "Diagonal", 5)
		with self.assertRaises(pc.ComboError):
			pc.arrange([part("A", 10, 10), part("B", 1, 1)], "Horizontal", -1)

	def test_merged_layout_draws_and_engineers(self):
		la = g.build_layout(100, 150, 5, 5, [{"width": None, "cells": [{"height": None, "opening_type": "Fixed"}]}])
		lb = g.build_layout(80, 120, 5, 5, [{"width": None, "cells": [{"height": None, "opening_type": "Fixed"}]}], shape=None)
		a = pc.arrange([part("A", 100, 150), part("B", 80, 120)], "Horizontal", 6)
		m = pc.merge_layouts(a, {"A": la, "B": lb})
		self.assertEqual([p["ref"] for p in m["panels"]], ["U1:C1R1", "U2:C1R1"])
		self.assertEqual(m["panels"][1]["x"], 111.0)                                            # 106 + frame 5
		svg = d.render_svg(m, {"Fixed": "Fixed"}, title="Combo")
		doc = minidom.parseString(svg)
		self.assertEqual(len([e for e in doc.getElementsByTagName("rect") if e.getAttribute("class") == "frame"]), 2)
		self.assertIn("U2", svg)

	def test_coupler_rows(self):
		a = pc.arrange([part("A", 100, 150, 3)], "Horizontal", 6)
		rows = pc.coupler_rows(a, "CP-1")
		self.assertEqual(len(rows), 1)
		self.assertEqual((rows[0]["qty"], rows[0]["length_mm"], rows[0]["refs"]), (2, 1500.0, "Coupler 1, Coupler 2"))
		self.assertEqual(pc.coupler_rows(a, None), [])


if __name__ == "__main__":
	unittest.main()
