import unittest

from construction_boq.utils import product_edit as pe
from construction_boq.utils import product_geometry as g
from construction_boq.utils import product_tree as pt

COLS = [{"column_no": 1, "width": None}]
CELLS = [{"column_no": 1, "row_no": 1, "height": None, "opening_type": "Sliding", "glass_type": "G6", "split": ""}]


class TestEdit(unittest.TestCase):
	def layout(self, cells, subs):
		cols, errs = pt.build_columns(COLS, cells, subs)
		self.assertEqual(errs, [])
		return g.build_layout(105, 105, 5, 5, cols)

	def test_refs(self):
		self.assertEqual(pe.parse_ref("C2R3"), (2, 3, ""))
		self.assertEqual(pe.parse_ref("C2R3.1.2"), (2, 3, "1.2"))
		for bad in ("", "C1", "R1C1", "C1R1.", "C1R1.a"):
			with self.assertRaises(pe.EditError):
				pe.parse_ref(bad)

	def test_split_then_nested_split_gives_a_valid_layout(self):
		cells, subs = pe.split(CELLS, [], "C1R1", "Vertical", 2)
		self.assertEqual([s["path"] for s in subs], ["1", "2"])
		self.assertEqual(subs[0]["opening_type"], "Sliding")                 # parent settings are copied
		cells, subs = pe.split(cells, subs, "C1R1.2", "Horizontal", 3)
		self.assertEqual(sorted(s["path"] for s in subs), ["1", "2", "2.1", "2.2", "2.3"])
		L = self.layout(cells, subs)
		self.assertEqual(sorted(p["ref"] for p in L["panels"]), ["C1R1.1", "C1R1.2.1", "C1R1.2.2", "C1R1.2.3"])

	def test_set_attrs_only_on_leaves(self):
		cells, subs = pe.split(CELLS, [], "C1R1", "Vertical", 2)
		cells2, subs2 = pe.set_attrs(cells, subs, "C1R1.1", {"opening_type": "Fixed", "handle_item": ""})
		self.assertEqual(subs2[0]["opening_type"], "Fixed")
		self.assertIsNone(subs2[0]["handle_item"])
		self.assertEqual(subs[0]["opening_type"], "Sliding")                  # the inputs are not modified
		with self.assertRaises(pe.EditError):
			pe.set_attrs(cells, subs, "C1R1", {"opening_type": "Fixed"})
		with self.assertRaises(pe.EditError):
			pe.set_attrs(cells, subs, "C1R1.1", {"width": 5})

	def test_unsplit(self):
		cells, subs = pe.split(CELLS, [], "C1R1", "Vertical", 2)
		cells, subs = pe.set_attrs(cells, subs, "C1R1.1", {"opening_type": "Fixed"})
		cells, subs = pe.split(cells, subs, "C1R1.2", "Horizontal", 2)
		cells, subs = pe.unsplit(cells, subs, "C1R1")
		self.assertEqual(subs, [])
		self.assertEqual((cells[0]["split"], cells[0]["opening_type"]), ("", "Fixed"))   # keeps the first part's settings
		with self.assertRaises(pe.EditError):
			pe.unsplit(cells, subs, "C1R1")

	def test_split_limits(self):
		for parts in (1, 9):
			with self.assertRaises(pe.EditError):
				pe.split(CELLS, [], "C1R1", "Vertical", parts)
		with self.assertRaises(pe.EditError):
			pe.split(CELLS, [], "C1R1", "Diagonal", 2)
		with self.assertRaises(pe.EditError):
			pe.split(CELLS, [], "C9R9", "Vertical", 2)
		cells, subs = pe.split(CELLS, [], "C1R1", "Vertical", 2)
		with self.assertRaises(pe.EditError):
			pe.split(cells, subs, "C1R1", "Vertical", 2)

	def test_apply_move_plan_round_trip(self):
		cells, subs = pe.split(CELLS, [], "C1R1", "Vertical", 2)
		L = self.layout(cells, subs)
		node = L["nodes"][0]
		div = next(m for m in L["mullions"] if m.get("kind") == "split")
		plan = g.plan_move(L, div, 10)
		_, cells2, subs2 = pe.apply_plan(COLS, cells, subs, plan)
		L2 = self.layout(cells2, subs2)
		w = [p["width"] for p in L2["panels"]]
		self.assertEqual(w, [node["sizes"][0] + 10, node["sizes"][1] - 10])


if __name__ == "__main__":
	unittest.main()
