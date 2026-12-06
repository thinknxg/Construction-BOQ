import unittest

from construction_boq.utils import op_time as ot

CARDS = [
	{"name": "JC1", "work_order": "WO1", "operation": "Cutting", "workstation": "Saw 1", "product_design": "D1", "for_quantity": 10, "time_required": 100,
		"logs": [{"employee": "E1", "from_time": "2026-12-01 08:00:00", "to_time": "2026-12-01 09:00:00", "time_in_mins": 60, "completed_qty": 4},
			{"employee": "E2", "from_time": "2026-12-02 08:00:00", "time_in_mins": 90, "completed_qty": 6}]},
	{"name": "JC2", "work_order": "WO1", "operation": "Assembly", "workstation": "Bench", "product_design": "D1", "for_quantity": 10, "time_required": 200,
		"logs": [{"employee": "E1", "from_time": "2026-12-02 10:00:00", "to_time": "2026-12-02 12:00:00", "completed_qty": 10}]},
	{"name": "JC3", "work_order": "WO2", "operation": "Cutting", "workstation": "Saw 1", "product_design": "D2", "for_quantity": 5, "time_required": 50, "logs": []},
]


class TestOpTime(unittest.TestCase):
	def test_log_rows_split_by_log(self):
		rows = ot.log_rows(CARDS)
		self.assertEqual(len(rows), 3)
		self.assertEqual((rows[0]["actual_mins"], rows[0]["planned_mins"]), (60, 40.0))      # 10 min per unit x 4
		self.assertEqual(rows[2]["actual_mins"], 120)                                          # minutes from the from / to times
		self.assertEqual(rows[1]["day"], "2026-12-02")

	def test_group_by_operation(self):
		g = {r["group"]: r for r in ot.group(ot.log_rows(CARDS), "Operation")}
		self.assertEqual(g["Cutting"]["actual_mins"], 150)
		self.assertEqual(g["Cutting"]["planned_mins"], 100.0)
		self.assertEqual(g["Cutting"]["efficiency_percent"], 66.7)
		self.assertEqual(g["Cutting"]["mins_per_unit"], 15.0)
		self.assertEqual(g["Cutting"]["variance_mins"], 50.0)
		self.assertEqual(g["Assembly"]["efficiency_percent"], 166.7)                           # planned 200 against 120 actual

	def test_group_by_employee_day_and_errors(self):
		rows = ot.log_rows(CARDS)
		e = {r["group"]: r for r in ot.group(rows, "Employee")}
		self.assertEqual(e["E1"]["cards"], 2)
		self.assertEqual([r["group"] for r in ot.group(rows, "Day")], ["2026-12-01", "2026-12-02"])
		self.assertEqual([r["group"] for r in ot.group(rows, "Month")], ["2026-12"])
		with self.assertRaises(ValueError):
			ot.group(rows, "Colour")

	def test_summary_and_open_cards(self):
		s = ot.summary(ot.log_rows(CARDS), CARDS)
		self.assertEqual((s["actual_hours"], s["planned_hours"], s["open_cards"], s["cards"]), (4.5, 5.0, 1, 3))
		self.assertEqual(s["efficiency_percent"], 111.1)
		self.assertIsNone(ot.summary([], [])["efficiency_percent"])

	def test_no_division_by_zero(self):
		cards = [{"name": "X", "operation": "Op", "for_quantity": 0, "time_required": 10, "logs": [{"time_in_mins": 5, "completed_qty": 0}]}]
		g = ot.group(ot.log_rows(cards), "Operation")[0]
		self.assertEqual((g["efficiency_percent"], g["mins_per_unit"]), (None, None))
