import unittest

from construction_boq.utils import dispatch_rules as d, requirements as r


class TestRequirements(unittest.TestCase):
	def test_shortages(self):
		req = [{"item_code": "A", "qty": 10, "uom": "m"}, {"item_code": "B", "qty": 4, "uom": "Nos"}, {"item_code": "C", "qty": 2, "uom": "Nos"}]
		s = r.shortages(req, {"A": 3.5, "B": 4, "C": 9})
		self.assertEqual([(x["item_code"], x["to_order"]) for x in s], [("A", 6.5)])
		self.assertEqual(len(r.shortages(req, {"A": 100}, net_of_stock=False)), 3)

	def test_merge_and_uom_clash(self):
		m = r.merge([{"item_code": "A", "qty": 1, "uom": "m"}], [{"item_code": "A", "qty": 2.5, "uom": "m"}, {"item_code": "B", "qty": 1, "uom": "Nos"}])
		self.assertEqual([(x["item_code"], x["qty"]) for x in m], [("A", 3.5), ("B", 1.0)])
		with self.assertRaises(ValueError):
			r.merge([{"item_code": "A", "qty": 1, "uom": "m"}], [{"item_code": "A", "qty": 1, "uom": "Nos"}])


class TestRules(unittest.TestCase):
	def test_dispatch(self):
		ins = [{"work_order": "W1", "status": "Passed"}, {"work_order": "W2", "status": "Failed"}, {"work_order": "W2", "status": "Passed"}, {"work_order": "W4", "status": "Open"}]
		b = d.dispatch_blockers(["W1", "W2", "W3", "W4"], ins)
		self.assertEqual(b, ["W2: has a Failed inspection", "W3: no Passed inspection", "W4: no Passed inspection"])

	def test_signoff(self):
		ok = [{"check_name": "Sealant", "result": "Pass"}, {"check_name": "Hinges", "result": "Not Applicable"}]
		self.assertEqual(d.signoff_problems(ok, "Mr X", "2026-12-10"), [])
		p = d.signoff_problems(ok + [{"check_name": "Level", "result": "Fail"}, {"check_name": "Drain"}], "", None)
		self.assertEqual(len(p), 4)


if __name__ == "__main__":
	unittest.main()
