import unittest

from construction_boq.utils import catalogue_import as ci

CSV = "Code,Material,System,Length,Cost,Description\nFR-1,Aluminium,SYS-A,6,12.5,Frame\nFR-1,Aluminium,SYS-A,6,1,dup\nSA-2,uPVC,SYS-A,6,x,Bad\nZZ,Wood,SYS-Q,-1,,Bad\nEX-3,Aluminium,SYS-A,5.8,\"1,200\",Exists\n"


class TestCatalogue(unittest.TestCase):
	def test_parse_aliases_and_errors(self):
		rows, errs = ci.parse(CSV)
		self.assertEqual((errs, len(rows)), ([], 5))
		self.assertEqual(rows[0]["profile_code"], "FR-1")
		self.assertEqual(ci.parse("")[1], ["The file is empty"])
		_, e = ci.parse("code,material\nA,B\n")
		self.assertIn("Missing required column 'profile_system'", e)
		_, e = ci.parse("code,material,system,length,foo\n")
		self.assertEqual(e, ["Unknown column 'foo'"])

	def test_validate(self):
		rows, _ = ci.parse(CSV)
		clean, errs = ci.validate(rows, {"Aluminium", "uPVC", "Wood"}, {"SYS-A": "Aluminium"}, existing_codes={"EX-3"})
		self.assertEqual([(c["profile_code"], c["_action"]) for c in clean], [("FR-1", "create"), ("EX-3", "update")])
		self.assertEqual(clean[1]["cost_per_metre"], 1200.0)
		msgs = {(e["line"], e["message"][:20]) for e in errs}
		self.assertIn((3, "Profile code FR-1 ap"), msgs)
		self.assertTrue(any(e["line"] == 4 and "Profile System SYS-A belongs" in e["message"] for e in errs))
		self.assertTrue(any(e["line"] == 4 and "not a number" in e["message"] for e in errs))
		self.assertTrue(any(e["line"] == 5 and "Unknown Profile System" in e["message"] for e in errs))
		self.assertTrue(any(e["line"] == 5 and "greater than zero" in e["message"] for e in errs))


if __name__ == "__main__":
	unittest.main()
