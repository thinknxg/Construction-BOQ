import frappe
from frappe.tests import IntegrationTestCase


def make_design(**kw):
	for m in ("Aluminium",):
		if not frappe.db.exists("Material Type", m):
			frappe.get_doc({"doctype": "Material Type", "material_type": m}).insert()
	if not frappe.db.exists("Profile System", "T-DESIGN-SYS"):
		frappe.get_doc({"doctype": "Profile System", "system_name": "T-DESIGN-SYS", "material_type": "Aluminium",
			"frame_width_mm": 50, "mullion_width_mm": 50}).insert()
	for o, s in (("Fixed", "Fixed"), ("Sliding", "Slide")):
		if not frappe.db.exists("Opening Type", o):
			frappe.get_doc({"doctype": "Opening Type", "opening_type": o, "symbol": s}).insert()
	d = frappe.get_doc(dict({"doctype": "Product Design", "design_title": "T Window", "material_type": "Aluminium",
		"profile_system": "T-DESIGN-SYS", "width": 200, "height": 150}, **kw))
	d.quick_layout(2, 1, "Sliding")
	for c in d.cells:
		if c.opening_type == "Sliding":
			c.direction = "Left"                                                  # the seeded Sliding type requires a travel direction
	return d.insert()


class IntegrationTestProductDesign(IntegrationTestCase):
	def test_panels_resolve(self):
		d = make_design()
		self.assertEqual([c.panel_width for c in d.cells], [92.5, 92.5])  # (200 - 10 - 5) / 2
		self.assertEqual(d.cells[0].panel_height, 140)

	def test_preview_returns_svg(self):
		self.assertIn("<svg", make_design().preview())

	def test_approved_design_is_locked_and_revisioned(self):
		d = make_design()
		d.approve()
		d.reload()
		d.width = 300
		self.assertRaises(frappe.ValidationError, d.save)
		d.reload()
		name = d.new_revision()
		new = frappe.get_doc("Product Design", name)
		self.assertEqual((new.revision, new.status, new.previous_revision), (2, "Draft", d.name))
		self.assertEqual(frappe.db.get_value("Product Design", d.name, "status"), "Obsolete")

	def test_bad_layout_rejected(self):
		d = make_design()
		d.columns[0].width = 500
		self.assertRaises(frappe.ValidationError, d.save)


class IntegrationTestProductDesignPhase3b(IntegrationTestCase):
	def test_split_and_drag(self):
		d = make_design()
		d.split_panel("C1R1", "Vertical", 2)
		d.insert() if d.is_new() else d.save()
		self.assertEqual(sorted(r.path for r in d.subpanels), ["1", "2"])
		self.assertEqual(len([p for p in d.preview().split('class="panel"') if p]) - 1, 3)      # C1R1.1, C1R1.2, C2R1
		svg = d.move_divider('{"kind": "split", "index": 1, "node": "C1R1"}', 5)
		self.assertIn("<svg", svg)
		self.assertEqual(round(d.subpanels[0].size - d.subpanels[1].size, 2), 10.0)
		d.save()
		d.unsplit_panel("C1R1")
		self.assertEqual(len(d.subpanels), 0)

	def test_arch_top_and_default_glass(self):
		d = make_design(frame_shape="Arch Top", arch_rise=20)
		layout = __import__("construction_boq.utils.product_design", fromlist=["x"]).compute_layout(d)
		self.assertEqual(layout["shape"], "Arch Top")
		self.assertIn("ARCH", [p["ref"] for p in layout["panels"]])

	def test_approved_design_cannot_be_dragged(self):
		d = make_design()
		d.approve()
		d.reload()
		self.assertRaises(frappe.ValidationError, d.move_divider, '{"kind": "col", "index": 1}', 5)

	def test_combination_takes_size_from_its_units(self):
		a = make_design()
		a.approve()
		b = make_design(design_title="T Window 2", width=100)
		b.approve()
		combo = frappe.get_doc({"doctype": "Product Design", "design_title": "T Combo", "design_kind": "Combination", "combination_direction": "Horizontal",
			"coupler_width_mm": 60, "parts": [{"part_design": a.name, "repeat": 1}, {"part_design": b.name, "repeat": 1}]})
		combo.insert()
		self.assertEqual((combo.width, combo.height), (306.0, 150.0))                        # 200 + 6 + 100
		self.assertEqual(combo.material_type, "Aluminium")


class IntegrationTestProductDesignShapes(IntegrationTestCase):
	def test_gable_raked_and_round(self):
		from construction_boq.utils import product_design as svc
		for shape, kw, ref in (("Gable Top", {"arch_rise": 30}, "GABLE"), ("Raked Top", {"arch_rise": 30, "rake_side": "Right"}, "RAKED")):
			d = make_design(frame_shape=shape, **kw)
			self.assertIn(ref, [p["ref"] for p in svc.compute_layout(d)["panels"]])
			self.assertIn("<polygon", d.preview())
		d = make_design(frame_shape="Round", width=100, height=100)
		self.assertEqual([p["ref"] for p in svc.compute_layout(d)["panels"]], ["ROUND"])
		self.assertLess(svc.area_cm2(d), 100 * 100)                                   # the circle is smaller than its box
