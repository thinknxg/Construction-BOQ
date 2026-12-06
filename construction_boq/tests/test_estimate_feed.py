import unittest

from construction_boq.utils import estimate_feed as ef

BOM = [{"item_code": "PR-1", "qty": 5.5, "uom": "Meter"}, {"item_code": "GL-6", "qty": 1.25, "uom": "Sqm"}, {"item_code": "GK-1", "qty": 8.0, "uom": "Meter"}]


class TestFeed(unittest.TestCase):
	def test_new_rows_are_added_times_work_qty(self):
		p = ef.plan([], "W1", BOM, 4)
		self.assertEqual({r["item_code"]: r["qty"] for r in p["add"]}, {"PR-1": 22.0, "GL-6": 5.0, "GK-1": 32.0})
		self.assertEqual((p["update"], p["remove"], p["kept_manual"]), ([], [], []))

	def test_second_run_updates_and_removes_stale_engineering_rows(self):
		comps = [{"name": "a", "item_code": "PR-1", "work_title": "W1", "engineering_qty": 1, "qty": 1},
			{"name": "b", "item_code": "OLD", "work_title": "W1", "engineering_qty": 1, "qty": 3},
			{"name": "c", "item_code": "GL-6", "work_title": "W1", "engineering_qty": 0, "qty": 9},
			{"name": "d", "item_code": "PR-1", "work_title": "W2", "engineering_qty": 1, "qty": 7}]
		p = ef.plan(comps, "W1", BOM, 2)
		self.assertEqual(p["update"], [("a", 11.0)])
		self.assertEqual(p["remove"], ["b"])
		self.assertEqual(p["kept_manual"], ["GL-6"])                           # typed by hand: left alone, not duplicated
		self.assertEqual([r["item_code"] for r in p["add"]], ["GK-1"])
		self.assertEqual(ef.plan(comps, "W1", BOM, 2, replace=False)["remove"], [])

	def test_duplicate_engineering_rows_of_one_item(self):
		comps = [{"name": "a", "item_code": "PR-1", "work_title": "W1", "engineering_qty": 1}, {"name": "b", "item_code": "PR-1", "work_title": "W1", "engineering_qty": 1}]
		p = ef.plan(comps, "W1", BOM[:1], 1)
		self.assertEqual((p["update"], p["remove"]), ([("a", 5.5)], ["b"]))
