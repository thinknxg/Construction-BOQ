import io
import unittest

from construction_boq.utils import catalogue_core as core
from construction_boq.utils import catalogue_import as ci
from construction_boq.utils import glass_import as gi


class TestCore(unittest.TestCase):
	def test_normalise(self):
		self.assertEqual(core.normalise_key(" FR-1 "), core.normalise_key("fr_1"))
		self.assertEqual(core.normalise_key("A.B/C d"), "abcd")

	def test_classify(self):
		ex = {"FR-1", "SA-2"}
		self.assertEqual(core.classify("NEW", ex), ("create", None))
		self.assertEqual(core.classify("FR-1", ex), ("update", None))
		self.assertEqual(core.classify("FR-1", ex, "skip"), ("skip", None))
		self.assertEqual(core.classify("FR-1", ex, "error")[0], "error")
		a, m = core.classify("fr 1", ex)
		self.assertEqual(a, "error"); self.assertIn("FR-1", m)
		with self.assertRaises(ValueError):
			core.classify("x", ex, "merge")

	def test_seen(self):
		s = core.Seen()
		self.assertIsNone(s.check("A-1", 2))
		self.assertIn("more than once", s.check("A-1", 5))
		self.assertIn("looks like", s.check("a1", 6))

	def test_xlsx_reading(self):
		try:
			import openpyxl
		except ImportError:
			self.skipTest("openpyxl not installed")
		wb = openpyxl.Workbook()
		ws = wb.active
		ws.append(["Code", "Material", "System", "Length", "Cost"])
		ws.append(["FR-1", "Aluminium", "SYS-A", 6.0, 12.5])
		ws.append([None, None, None, None, None])
		ws.append(["FR-2", "Aluminium", "SYS-A", 5.8, None])
		buf = io.BytesIO(); wb.save(buf)
		text = core.to_csv_text("cat.xlsx", buf.getvalue())
		rows, errs = ci.parse(text)
		self.assertEqual(errs, [])
		self.assertEqual([(r["profile_code"], r["stock_length"], r.get("cost_per_metre")) for r in rows], [("FR-1", "6", "12.5"), ("FR-2", "5.8", "")])
		clean, e = ci.validate(rows, {"Aluminium"}, {"SYS-A": "Aluminium"})
		self.assertEqual((len(clean), e), (2, []))

	def test_csv_bytes_and_bom(self):
		self.assertEqual(core.to_csv_text("a.csv", "a,b\n1,2\n".encode("utf-8-sig")).strip(), "a,b\n1,2")
		with self.assertRaises(ValueError):
			core.to_csv_text("old.xls", b"x")


class TestProfileDuplicates(unittest.TestCase):
	CSV = "code,material,system,length\nFR-1,Aluminium,S,6\nSA-2,Aluminium,S,6\nfr 1,Aluminium,S,6\nNEW,Aluminium,S,6\n"

	def run_it(self, policy, existing):
		rows, _ = ci.parse(self.CSV)
		return ci.validate(rows, {"Aluminium"}, {"S": "Aluminium"}, existing, policy)

	def test_update_policy(self):
		clean, errs = self.run_it("update", {"FR-1", "SA-2"})
		self.assertEqual([(c["profile_code"], c["_action"]) for c in clean], [("FR-1", "update"), ("SA-2", "update"), ("NEW", "create")])
		self.assertEqual([e["line"] for e in errs], [4])      # fr 1 repeats FR-1 within the file

	def test_skip_policy(self):
		clean, _ = self.run_it("skip", {"FR-1", "SA-2"})
		self.assertEqual([(c["profile_code"], c["_action"]) for c in clean], [("FR-1", "skip"), ("SA-2", "skip"), ("NEW", "create")])

	def test_error_policy(self):
		clean, errs = self.run_it("error", {"FR-1", "SA-2"})
		self.assertEqual([c["profile_code"] for c in clean], ["NEW"])
		self.assertEqual(sorted(e["line"] for e in errs), [2, 3, 4])

	def test_near_duplicate_of_existing(self):
		rows, _ = ci.parse("code,material,system,length\nfr_1,Aluminium,S,6\n")
		clean, errs = ci.validate(rows, {"Aluminium"}, {"S": "Aluminium"}, {"FR-1"})
		self.assertEqual(clean, [])
		self.assertIn("looks like the existing FR-1", errs[0]["message"])


class TestGlassImport(unittest.TestCase):
	CSV = ("name,thickness,category,cost,wastage\n6mm Clear,6,float,10,5\n6mm Clear,6,Float,10,5\nBad,0,Float,1,1\n"
		"Odd,5,Mirror,1,1\nHot,5,Tinted,x,1\nWaste,5,Tinted,1,150\n,5,,,\nExisting,8,Laminated,2,\n")

	def test_validate(self):
		rows, errs = gi.parse(self.CSV)
		self.assertEqual(errs, [])
		clean, e = gi.validate(rows, {"Existing"})
		self.assertEqual([(c["glass_type_name"], c["_action"], c["glass_category"]) for c in clean], [("6mm Clear", "create", "Float"), ("Existing", "update", "Laminated")])
		by_line = {x["line"]: x["message"] for x in e}
		self.assertIn("more than once", by_line[3]); self.assertIn("greater than zero", by_line[4])
		self.assertIn("Unknown glass category", by_line[5]); self.assertIn("not a number", by_line[6]); self.assertIn("cannot exceed 100", by_line[7])

	def test_missing_required_and_unknown_column(self):
		self.assertIn("Missing required column 'thickness_mm'", gi.parse("name\nA\n")[1])
		self.assertEqual(gi.parse("name,thickness,bogus\n")[1], ["Unknown column 'bogus'"])


if __name__ == "__main__":
	unittest.main()
