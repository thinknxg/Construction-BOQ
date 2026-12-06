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


def _item(code, uom):
	if not frappe.db.exists("Item", code):
		frappe.get_doc({"doctype": "Item", "item_code": code, "item_name": code, "item_group": "All Item Groups", "stock_uom": uom, "is_stock_item": 0}).insert()
	return code


class IntegrationTestGlazing(IntegrationTestCase):
	"""Glass build-up, edge processing, beading and gasket rules on a saved Profile System (test data, not a manufacturer's)."""

	def setUp(self):
		self.design = system_with_rules()
		for code in ("T-GL6", "T-IGU"):
			if not frappe.db.exists("Glass Type", code):
				frappe.get_doc({"doctype": "Glass Type", "glass_type_name": code, "thickness_mm": 6, "item": _item("T-ITEM-" + code, "Square Meter")}).insert()
		if not frappe.db.exists("Glass Edge Process", "T-Seam"):
			frappe.get_doc({"doctype": "Glass Edge Process", "process_name": "T-Seam", "rate_per_m": 1.5, "item": _item("T-EDGE", "Meter")}).insert()
		igu = frappe.get_doc("Glass Type", "T-IGU")
		igu.edge_process = "T-Seam"
		igu.set("layers", [{"layer_type": "Pane", "glass_type": "T-GL6"}, {"layer_type": "Spacer", "item": _item("T-SPACER", "Meter"), "thickness_mm": 12, "inset_mm": 4},
			{"layer_type": "Pane", "glass_type": "T-GL6"}])
		igu.save()
		self.igu = igu

	def test_build_up_thickness_and_validation(self):
		self.assertEqual(self.igu.build_thickness_mm, 24)                       # panes take the component thickness (6 + 12 + 6)
		bad = frappe.get_doc("Glass Type", "T-GL6")
		bad.append("layers", {"layer_type": "Pane", "glass_type": "T-IGU"})
		bad.append("layers", {"layer_type": "Pane", "glass_type": "T-GL6"})
		self.assertRaises(frappe.ValidationError, bad.save)                     # a pane cannot itself have a build-up / contain itself

	def test_engineering_expands_the_unit(self):
		d = self.design
		d.default_glass_type = "T-IGU"
		d.save()
		s = frappe.get_doc("Profile System", "T-DESIGN-SYS")
		s.set("glazing_rules", [
			{"rule_type": "Beading", "piece": "Bead", "profile": "T-SA", "sides": "All Sides", "adjust_mm": 2, "multiplier": 1, "angle_1": 45, "angle_2": 45, "joint_type": "Mitre"},
			{"rule_type": "Gasket", "piece": "Gasket", "item": _item("T-GASKET", "Meter"), "sides": "All Sides", "multiplier": 2, "waste_percent": 5}])
		s.save()
		e = engineering.design_engineering(d)
		self.assertTrue(any(r["component_type"] == "Beading" for r in e["cutting"]))
		self.assertEqual({p["glass_type"] for p in e["glazing"]["panes"]}, {"T-GL6"})
		self.assertTrue(e["glazing"]["spacers"] and e["glazing"]["edges"] and e["gaskets"])
		rows = engineering.with_consumption(e)["glazing_rows"]
		self.assertTrue({"Pane", "Spacer", "Edge processing", "Gasket"} <= {r["category"] for r in rows})

	def test_glazing_rule_needs_its_profile_or_item(self):
		s = frappe.get_doc("Profile System", "T-DESIGN-SYS")
		s.set("glazing_rules", [{"rule_type": "Gasket", "piece": "G", "sides": "All Sides", "multiplier": 1}])
		self.assertRaises(frappe.ValidationError, s.save)

	def test_apply_engineering_quantities_to_estimate(self):
		from construction_boq.construction_boq.doctype.estimate.test_estimate import setup_catalog
		d = self.design
		d.default_glass_type = "T-GL6"
		d.save()
		for prof in ("T-FR", "T-SA"):                                             # the BOM needs a stock Item per profile
			frappe.db.set_value("Profile", prof, "item", _item("T-ITEM-" + prof, "Meter"))
		d.approve()
		items = setup_catalog()
		est = frappe.get_doc({"doctype": "Estimate", "project_title": "feed", "works": [{"work_title": items["SW"], "product_design": d.name, "qty": 2}]}).insert()
		first = est.apply_engineering()
		self.assertGreater(first["added"], 0)
		est.save()
		fed = [c for c in est.components if c.engineering_qty]
		self.assertTrue(fed)
		est.apply_engineering()                                                # a second run updates the same rows
		self.assertEqual(len([c for c in est.components if c.engineering_qty]), len(fed))
