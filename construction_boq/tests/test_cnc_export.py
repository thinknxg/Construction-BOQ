import csv, io, json, unittest

from construction_boq.utils import cnc_export as c

PLANS = [{"profile": "FR", "bars": [{"bar_no": 1, "source": "Stock", "length_mm": 6000, "offcut_mm": 1000, "pieces": [
	{"length_mm": 2500, "piece": "Top", "angle_1": 45, "angle_2": 45, "joint_type": "Mitre", "refs": "C1R1"},
	{"length_mm": 2500, "piece": "Bottom"}]}]}]


class TestExport(unittest.TestCase):
	def test_csv_roundtrip(self):
		rows = list(csv.DictReader(io.StringIO(c.export("Generic CSV", PLANS))))
		self.assertEqual(len(rows), 2)
		self.assertEqual((rows[0]["length_mm"], rows[0]["angle_1"], rows[0]["joint"], rows[0]["offcut_mm"]), ("2500", "45", "Mitre", ""))
		self.assertEqual(rows[1]["offcut_mm"], "1000")

	def test_text_and_json(self):
		self.assertIn("Bar 1 [Stock 6000 mm]", c.export("Saw List (text)", PLANS))
		self.assertEqual(json.loads(c.export("JSON", PLANS))[0]["profile"], "FR")

	def test_unknown_format(self):
		with self.assertRaises(ValueError):
			c.export("Elumatec", PLANS)

	def test_custom_adapter_registers(self):
		@c.adapter("X")
		def x(plans): return "x"
		self.assertEqual(c.export("X", PLANS), "x")
		del c.ADAPTERS["X"]


if __name__ == "__main__":
	unittest.main()
