import frappe
from frappe.tests import IntegrationTestCase

from construction_boq.construction_boq.doctype.product_design.test_product_design import make_design
from construction_boq.utils import engineering


def system_with_rules():
	d = make_design()
	for code, cat in (("T-FR", "Outer Frame"), ("T-SA", "Sash")):
		if not frappe.db.exists("Profile", code):
			frappe.get_doc({"doctype": "Profile", "profile_code": code, "material_type": "Aluminium", "profile_system": "T-DESIGN-SYS",
				"profile_category": cat, "stock_length": 6, "saw_kerf_mm": 3}).insert()
	s = frappe.get_doc("Profile System", "T-DESIGN-SYS")
	s.set("parameters", [{"param_name": "OV", "value": 20}])
	s.set("cutting_rules", [
		{"scope": "Product", "component_type": "Outer Frame", "piece": "Frame top/bottom", "profile": "T-FR", "qty_formula": "2", "length_formula": "W", "angle_1": 45, "angle_2": 45, "joint_type": "Mitre"},
		{"scope": "Panel", "opening_type": "Sliding", "component_type": "Sash", "piece": "Sash top/bottom", "profile": "T-SA", "qty_formula": "2", "length_formula": "PW + 2*OV"},
	])
	s.glass_width_formula, s.glass_height_formula = "PW - 2*OV", "PH - 2*OV"
	s.save()
	return d


class IntegrationTestEngineering(IntegrationTestCase):
	def test_cutting_and_glass_follow_the_system_rules(self):
		d = system_with_rules()
		e = engineering.design_engineering(d)
		rows = {r["piece"]: r for r in e["cutting"]}
		self.assertEqual((rows["Frame top/bottom"]["length_mm"], rows["Frame top/bottom"]["qty"]), (2000, 2))
		self.assertEqual((rows["Sash top/bottom"]["length_mm"], rows["Sash top/bottom"]["qty"]), (965, 4))
		self.assertEqual(e["glass"][0]["width_mm"], 885)  # 925 - 40

	def test_bad_formula_rejected_on_save(self):
		system_with_rules()
		s = frappe.get_doc("Profile System", "T-DESIGN-SYS")
		s.cutting_rules[0].length_formula = "__import__('os').getcwd()"
		self.assertRaises(frappe.ValidationError, s.save)
		s.reload()
		s.cutting_rules[0].length_formula = "W - NOT_A_VARIABLE"
		self.assertRaises(frappe.ValidationError, s.save)

	def test_reserved_parameter_name_rejected(self):
		system_with_rules()
		s = frappe.get_doc("Profile System", "T-DESIGN-SYS")
		s.append("parameters", {"param_name": "W", "value": 1})
		self.assertRaises(frappe.ValidationError, s.save)

	def test_estimate_aggregates_by_work_quantity(self):
		from construction_boq.construction_boq.doctype.estimate.test_estimate import setup_catalog
		d = system_with_rules()
		d.approve()
		items = setup_catalog()
		est = frappe.get_doc({"doctype": "Estimate", "project_title": "eng",
			"works": [{"work_title": items["SW"], "product_design": d.name, "qty": 3}]}).insert()
		e = engineering.estimate_engineering(est)
		top = next(r for r in e["cutting"] if r["piece"] == "Frame top/bottom")
		self.assertEqual(top["qty"], 6)  # 2 pieces x 3 units
