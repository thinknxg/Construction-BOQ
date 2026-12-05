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
