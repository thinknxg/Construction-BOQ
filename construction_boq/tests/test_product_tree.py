import unittest

from construction_boq.utils import product_geometry as g
from construction_boq.utils import product_tree as pt

COLS = [{"column_no": 1, "width": None}, {"column_no": 2, "width": None}]


def cell(c, r, **kw):
	return dict({"column_no": c, "row_no": r, "height": None, "opening_type": "Fixed"}, **kw)


def sub(c, r, path, **kw):
	return dict({"cell_column": c, "cell_row": r, "path": path}, **kw)


class TestProductTree(unittest.TestCase):
	def test_flat_design_is_unchanged(self):
		cols, errs = pt.build_columns(COLS, [cell(1, 1), cell(2, 1), cell(2, 2, height=40)], [])
		self.assertEqual(errs, [])
		self.assertEqual([len(c["cells"]) for c in cols], [1, 2])
		self.assertEqual(cols[1]["cells"][1]["height"], 40.0)
		L = g.build_layout(200, 150, 5, 5, cols)
		self.assertEqual([p["ref"] for p in L["panels"]], ["C1R1", "C2R1", "C2R2"])

	def test_nested_rows_build_a_layout(self):
		subs = [sub(1, 1, "1", opening_type="Sliding", glass_type="G6"), sub(1, 1, "2", split="Horizontal", size=30),
			sub(1, 1, "2.1", opening_type="Fixed", size=25), sub(1, 1, "2.2", opening_type="Fixed")]
		cols, errs = pt.build_columns(COLS[:1], [cell(1, 1, split="Vertical")], subs)
		self.assertEqual(errs, [])
		L = g.build_layout(105, 105, 5, 5, cols)
		refs = pt.leaf_refs(L)
		self.assertEqual(sorted(refs), ["C1R1.1", "C1R1.2.1", "C1R1.2.2"])
		self.assertEqual(refs["C1R1.1"]["opening_type"], "Sliding")
		self.assertEqual(refs["C1R1.2.1"]["height"], 25.0)
		self.assertEqual((refs["C1R1.1"]["width"], refs["C1R1.2.2"]["width"]), (60.0, 30.0))   # 95 - 5 mullion = 90: child 2 is 30, child 1 takes the rest

	def test_attributes_pass_through(self):
		cols, _ = pt.build_columns(COLS[:1], [cell(1, 1, handle_item="H1", handle_position="Left", lock_item="L1", hardware_set="HS")], [])
		L = g.build_layout(100, 100, 5, 5, cols)
		p = L["panels"][0]
		self.assertEqual((p["handle_item"], p["handle_position"], p["lock_item"], p["hardware_set"]), ("H1", "Left", "L1", "HS"))

	def test_errors(self):
		_, e = pt.build_columns(COLS[:1], [cell(1, 1, split="Vertical")], [sub(1, 1, "1")])
		self.assertTrue(any("at least two" in x for x in e))
		_, e = pt.build_columns(COLS[:1], [cell(1, 1)], [sub(1, 1, "1"), sub(1, 1, "2")])
		self.assertTrue(any("no split" in x for x in e))
		_, e = pt.build_columns(COLS[:1], [cell(1, 1, split="Vertical")], [sub(1, 1, "1"), sub(1, 1, "3")])
		self.assertTrue(any("numbered 1, 2" in x for x in e))
		_, e = pt.build_columns(COLS[:1], [cell(1, 1)], [sub(2, 1, "1")])
		self.assertTrue(any("does not exist" in x for x in e))
		_, e = pt.build_columns(COLS[:1], [cell(1, 1, split="Vertical")], [sub(1, 1, "1"), sub(1, 1, "2"), sub(1, 1, "2.1")])
		self.assertTrue(any("no split direction" in x for x in e))
		_, e = pt.build_columns(COLS[:1], [cell(1, 1, split="Vertical")], [sub(1, 1, "1"), sub(1, 1, "1")])
		self.assertTrue(any("twice" in x for x in e))
		_, e = pt.build_columns(COLS[:1], [cell(1, 1)], [sub(1, 1, "a.b")])
		self.assertTrue(any("not a chain" in x for x in e))


if __name__ == "__main__":
	unittest.main()
