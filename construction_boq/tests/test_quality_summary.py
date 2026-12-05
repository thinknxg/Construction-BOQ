import unittest

from construction_boq.utils.quality_summary import summarise


class TestQuality(unittest.TestCase):
	def test_rollup(self):
		rows = summarise([
			{"product_design": "A", "status": "Passed", "inspected_qty": 10, "rejected_qty": 0},
			{"product_design": "A", "status": "Failed", "inspected_qty": 10, "rejected_qty": 2},
			{"product_design": "B", "status": "Open", "inspected_qty": 5, "rejected_qty": 0}])
		a, b, t = rows
		self.assertEqual((a["passed"], a["failed"], a["rejection_percent"]), (1, 1, 10.0))
		self.assertEqual(b["open"], 1)
		self.assertEqual((t["product_design"], t["inspections"], t["rejection_percent"]), ("Total", 3, 8.0))

	def test_empty(self):
		self.assertEqual(summarise([]), [])


if __name__ == "__main__":
	unittest.main()
