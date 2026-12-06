import io
import unittest

from construction_boq.utils import catalogue_core as core
from construction_boq.utils import price_import as pi

ITEMS = {"P1": "Metre", "G1": "Nos"}
UOMS = {"Metre", "Nos", "Bar"}


class TestPriceImport(unittest.TestCase):
	def run_it(self, body, existing=None, policy="update", suppliers=("S1",)):
		rows, errs = pi.parse("item,price,unit,from,to,supplier,min qty\n".replace("min qty", "min_qty") + body)
		self.assertEqual(errs, [])
		return pi.validate(rows, ITEMS, UOMS, set(suppliers), existing or {}, policy)

	def test_dates(self):
		self.assertEqual(pi.parse_date("2026-01-05"), "2026-01-05")
		self.assertEqual(pi.parse_date("2026-01-05 00:00:00"), "2026-01-05")
		self.assertEqual(pi.parse_date("05/01/2026"), "2026-01-05")      # day first
		self.assertEqual(pi.parse_date("5-1-2026"), "2026-01-05")
		self.assertIsNone(pi.parse_date(" "))
		for bad in ("31/02/2026", "2026/01/05", "soon"):
			with self.assertRaises(ValueError):
				pi.parse_date(bad)

	def test_create_defaults_uom_to_item_stock_uom(self):
		clean, errs = self.run_it("P1,12.5,,,,,\nG1,\"1,200\",Bar,01/01/2026,31/12/2026,S1,10\n")
		self.assertEqual(errs, [])
		self.assertEqual((clean[0]["uom"], clean[0]["rate"], clean[0]["valid_from"], clean[0]["_action"]), ("Metre", 12.5, None, "create"))
		self.assertEqual((clean[1]["rate"], clean[1]["valid_from"], clean[1]["valid_upto"], clean[1]["supplier"], clean[1]["min_qty"]), (1200.0, "2026-01-01", "2026-12-31", "S1", 10.0))

	def test_errors(self):
		clean, errs = self.run_it("NOPE,1,,,,,\nP1,x,,,,,\nP1,-2,,,,,\nP1,1,Furlong,,,,\nP1,1,,2026-05-01,2026-04-01,,\nP1,1,,,,S9,\nP1,1,,never,,,\nP1,1,,,,,-3\n")
		self.assertEqual(clean, [])
		msgs = " | ".join(e["message"] for e in errs)
		for frag in ("does not exist", "must be a number", "Unknown UOM", "valid_upto is before", "Unknown Supplier", "is not a date", "min_qty"):
			self.assertIn(frag, msgs)
		self.assertEqual(len(errs), 8)

	def test_in_file_duplicate_is_by_item_uom_and_start_date(self):
		clean, errs = self.run_it("P1,1,,2026-01-01,,,\nP1,2,,2026-01-01,,,\nP1,3,,2026-06-01,,,\nP1,4,Bar,2026-01-01,,,\n")
		self.assertEqual([(c["rate"]) for c in clean], [1.0, 3.0, 4.0])
		self.assertEqual([e["line"] for e in errs], [3])

	def test_existing_price_policy(self):
		ex = {("P1", "Metre", "2026-01-01"): "IP-1"}
		body = "P1,9,,2026-01-01,,,\nP1,8,,2026-02-01,,,\n"
		clean, errs = self.run_it(body, ex, "update")
		self.assertEqual([(c["_action"], c.get("_name")) for c in clean], [("update", "IP-1"), ("create", None)])
		clean, _ = self.run_it(body, ex, "skip")
		self.assertEqual([c["_action"] for c in clean], ["skip", "create"])
		clean, errs = self.run_it(body, ex, "error")
		self.assertEqual((len(clean), len(errs)), (1, 1))
		with self.assertRaises(ValueError):
			self.run_it(body, ex, "merge")

	def test_excel_dates_and_numbers(self):
		try:
			import datetime, openpyxl
		except ImportError:
			self.skipTest("openpyxl missing")
		wb = openpyxl.Workbook()
		ws = wb.active
		ws.append(["Item", "Price", "From"])
		ws.append(["P1", 12.5, datetime.date(2026, 3, 1)])
		ws.append(["G1", 7, datetime.datetime(2026, 4, 2, 0, 0)])
		buf = io.BytesIO(); wb.save(buf)
		rows, errs = pi.parse(core.to_csv_text("prices.xlsx", buf.getvalue()))
		self.assertEqual(errs, [])
		clean, e = pi.validate(rows, ITEMS, UOMS, set(), {})
		self.assertEqual((e, [(c["rate"], c["valid_from"]) for c in clean]), ([], [(12.5, "2026-03-01"), (7.0, "2026-04-02")]))


if __name__ == "__main__":
	unittest.main()
