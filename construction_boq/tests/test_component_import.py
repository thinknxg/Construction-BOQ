import unittest

from construction_boq.utils import component_import as cm


class TestComponentItems(unittest.TestCase):
	CSV = ("code,name,type,group,uom,description\nHN-1,Handle,hardware,Hardware,Nos,Chrome\nGK-1,Gasket,Gasket,,Metre,\n"
		"hn 1,Handle again,Hardware,Hardware,Nos,\nOLD-1,Old item,accessory,,,\nBAD,Bad,Widget,Hardware,Nos,\nX1,X,Hardware,Nowhere,Nos,\n")

	def run_it(self, policy="update"):
		rows, errs = cm.parse("Component Item", self.CSV)
		self.assertEqual(errs, [])
		return cm.validate_items(rows, {"Hardware"}, {"Nos", "Metre"}, {"OLD-1"}, policy)

	def test_create_update_and_errors(self):
		clean, errs = self.run_it()
		self.assertEqual([(c["item_code"], c["_action"], c["component_type"]) for c in clean], [("HN-1", "create", "Hardware"), ("OLD-1", "update", "Accessory")])
		by = {e["line"]: e["message"] for e in errs}
		self.assertIn("Item group is required for a new item", by[3])       # GK-1 new without a group
		self.assertIn("looks like", by[4])                                  # 'hn 1' vs HN-1 in the file
		self.assertIn("Unknown component type", by[6])
		self.assertIn("Unknown Item Group 'Nowhere'", by[7])

	def test_skip_and_error_policy(self):
		clean, _ = self.run_it("skip")
		self.assertEqual([c["_action"] for c in clean if c["item_code"] == "OLD-1"], ["skip"])
		clean, errs = self.run_it("error")
		self.assertNotIn("OLD-1", [c["item_code"] for c in clean])
		self.assertTrue(any("already exists" in e["message"] for e in errs))

	def test_header_problems(self):
		self.assertIn("Missing required column 'component_type'", cm.parse("Component Item", "code,name\nA,B\n")[1])
		self.assertEqual(cm.parse("Component Item", "code,name,type,color\n")[1], ["Unknown column 'color'"])


class TestHardwareSets(unittest.TestCase):
	SYSTEMS = {"SYS-A": {"hinge_gap"}}
	OPEN = {"Sliding", "Fixed"}
	ITEMS = {"ROLLER", "LOCK", "HINGE"}

	def run_it(self, csv, existing=(), covered=None, policy="update"):
		rows, errs = cm.parse("Hardware Set", csv)
		self.assertEqual(errs, [])
		return cm.validate_hardware_sets(rows, self.SYSTEMS, self.OPEN, self.ITEMS, existing, covered or {}, policy)

	def test_groups_rows_into_a_set(self):
		clean, errs = self.run_it("set,system,opening,item,qty\nS1,SYS-A,Sliding,ROLLER,2\nS1,SYS-A,Sliding,LOCK,\nS2,SYS-A,Fixed,HINGE,hinge_gap*2\n")
		self.assertEqual(errs, [])
		self.assertEqual([(s["set_name"], [(i["item_code"], i["qty_formula"]) for i in s["items"]]) for s in clean],
			[("S1", [("ROLLER", "2"), ("LOCK", "1")]), ("S2", [("HINGE", "hinge_gap*2")])])

	def test_errors(self):
		clean, errs = self.run_it("set,system,opening,item,qty\nS1,SYS-A,Sliding,NOPE,2\nS1,SYS-A,Fixed,LOCK,1\nS3,SYS-X,Sliding,LOCK,1\n"
			"S4,SYS-A,Sliding,LOCK,bogus+1\nS5,SYS-A,Sliding,LOCK,1\nS5,SYS-A,Sliding,LOCK,2\n")
		self.assertEqual(clean, [])
		msgs = " | ".join(e["message"] for e in errs)
		for frag in ("does not exist", "same profile system and opening type", "Unknown Profile System", "Unknown variable", "appears twice"):
			self.assertIn(frag, msgs)

	def test_one_enabled_set_per_system_and_opening(self):
		csv = "set,system,opening,item,qty\nNEW,SYS-A,Sliding,LOCK,1\n"
		clean, errs = self.run_it(csv, covered={("SYS-A", "Sliding"): "OLDSET"})
		self.assertEqual(clean, [])
		self.assertIn("already covers", errs[0]["message"])
		clean, errs = self.run_it(csv.replace("NEW", "OLDSET"), existing={"OLDSET"}, covered={("SYS-A", "Sliding"): "OLDSET"})
		self.assertEqual((len(clean), errs, clean[0]["_action"]), (1, [], "update"))


class TestCuttingRules(unittest.TestCase):
	HEAD = "template,material,scope,piece,profile,length,qty,angle_1,angle_2,joint,opening\n"

	def run_it(self, body, existing=(), policy="update"):
		rows, errs = cm.parse("Cutting Rules", self.HEAD + body)
		self.assertEqual(errs, [])
		return cm.validate_cutting_rules(rows, {"FR", "SASH"}, {"Sliding"}, {"Aluminium"}, existing, policy)

	def test_valid_template(self):
		clean, errs = self.run_it("T1,Aluminium,Product,Frame top,FR,W - 2*F,2,45,45,mitre,\nT1,Aluminium,panel,Sash,SASH,PH - sash_gap,,90,90,,sliding\n")
		self.assertEqual(errs, [])
		r = clean[0]["rules"]
		self.assertEqual((clean[0]["template_name"], clean[0]["material_type"], clean[0]["_action"]), ("T1", "Aluminium", "create"))
		self.assertEqual((r[0]["joint_type"], r[0]["qty_formula"], r[0]["angle_1"]), ("Mitre", "2", 45.0))
		self.assertEqual((r[1]["scope"], r[1]["qty_formula"], r[1]["opening_type"]), ("Panel", "1", "Sliding"))   # parameters are allowed: only syntax is checked

	def test_errors(self):
		clean, errs = self.run_it("T2,Aluminium,Wall,P,FR,W,1,0,0,,\nT2,Aluminium,Product,P,NOPE,W,1,0,0,,\nT2,Aluminium,Product,P,FR,W +,1,0,0,,\n"
			"T2,Aluminium,Product,P,FR,W,1,200,0,,\nT2,Aluminium,Product,P,FR,W,1,0,0,Glue,\nT2,Aluminium,Product,P,FR,W,1,0,0,,Sliding\nT2,Aluminium,Product,P,FR,__import__('os'),1,0,0,,\n")
		self.assertEqual(clean, [])
		msgs = " | ".join(e["message"] for e in errs)
		for frag in ("Unknown scope", "Unknown Profile", "length formula", "between 0 and 180", "Unknown joint type", "only applies to Panel"):
			self.assertIn(frag, msgs)
		self.assertEqual(len(errs), 7)

	def test_frame_shape_column(self):
		rows, errs = cm.parse("Cutting Rules", "template,scope,piece,profile,length,frame_shape\nT5,Product,Top arc,FR,ARCO,arch top\nT5,Product,Top,FR,W,Rectangle\n")
		self.assertEqual(errs, [])
		clean, e = cm.validate_cutting_rules(rows, {"FR"}, set(), set(), set())
		self.assertEqual((e, [r["frame_shape"] for r in clean[0]["rules"]]), ([], ["Arch Top", "Rectangle"]))
		rows, _ = cm.parse("Cutting Rules", "template,scope,piece,profile,length,frame_shape\nT6,Product,Top,FR,W,Oval\n")
		self.assertIn("Unknown frame shape", cm.validate_cutting_rules(rows, {"FR"}, set(), set(), set())[1][0]["message"])

	def test_template_level_checks(self):
		clean, errs = self.run_it("T3,Aluminium,Product,P,FR,W,1,0,0,,\nT3,Wood,Product,P,FR,W,1,0,0,,\n")
		self.assertIn("mixes material types", errs[0]["message"])
		clean, errs = self.run_it("T4,Aluminium,Product,P,FR,W,1,0,0,,\n", existing={"T4"}, policy="skip")
		self.assertEqual(clean[0]["_action"], "skip")
		clean, errs = self.run_it("t 4,Aluminium,Product,P,FR,W,1,0,0,,\n", existing={"T4"})
		self.assertIn("looks like", errs[0]["message"])


if __name__ == "__main__":
	unittest.main()
