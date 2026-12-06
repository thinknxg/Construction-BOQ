import frappe
from frappe.tests import IntegrationTestCase


class IntegrationTestProfile(IntegrationTestCase):
	def _system(self, name, material):
		if not frappe.db.exists("Material Type", material):
			frappe.get_doc({"doctype": "Material Type", "material_type": material}).insert()
		if not frappe.db.exists("Profile System", name):
			frappe.get_doc({"doctype": "Profile System", "system_name": name, "material_type": material}).insert()
		return name

	def test_profile_material_must_match_system(self):
		sys_ = self._system("T-ALU-SYS", "Aluminium")
		p = frappe.get_doc({"doctype": "Profile", "profile_code": "T-P1", "material_type": "uPVC", "profile_system": sys_})
		if not frappe.db.exists("Material Type", "uPVC"):
			frappe.get_doc({"doctype": "Material Type", "material_type": "uPVC"}).insert()
		self.assertRaises(frappe.ValidationError, p.insert)

	def test_stock_length_positive(self):
		sys_ = self._system("T-ALU-SYS", "Aluminium")
		p = frappe.get_doc({"doctype": "Profile", "profile_code": "T-P2", "material_type": "Aluminium", "profile_system": sys_, "stock_length": 0})
		self.assertRaises(frappe.ValidationError, p.insert)

	def _mk(self, code):
		sys_ = self._system("T-ALU-SYS2", "Aluminium")
		return frappe.get_doc({"doctype": "Profile", "profile_code": code, "profile_system": sys_, "material_type": "Aluminium", "stock_length": 6000}).insert()

	def test_duplicate_profile_name_rejected_case_insensitively(self):
		self._mk("T-DUP-PROF")
		self.assertRaises(frappe.ValidationError, self._mk, "t-dup-prof")

	def test_linked_profile_cannot_be_deleted_and_item_keeps_link_after_edit(self):
		p = self._mk("T-LINK-PROF")
		if not frappe.db.exists("Item", "T-PROF-ITEM"):
			frappe.get_doc({"doctype": "Item", "item_code": "T-PROF-ITEM", "item_name": "T-PROF-ITEM", "item_group": "All Item Groups", "stock_uom": "Nos", "profile": p.name}).insert()
		frappe.db.set_value("Item", "T-PROF-ITEM", "profile", p.name)
		self.assertRaises(frappe.LinkExistsError, p.delete)
		p.reload(); p.description = "changed"; p.save()
		self.assertEqual(frappe.db.get_value("Item", "T-PROF-ITEM", "profile"), p.name)
		self.assertEqual(frappe.get_all("Item", filters={"profile": p.name}, pluck="name"), ["T-PROF-ITEM"])

	def test_estimate_component_keeps_item_profile(self):
		p = self._mk("T-EST-PROF")
		frappe.db.set_value("Item", "T-PROF-ITEM", "profile", p.name) if frappe.db.exists("Item", "T-PROF-ITEM") else None
		from construction_boq.utils import item_picker
		r = item_picker.search_items(profile=p.name)
		self.assertTrue(all(row.get("profile") == p.name for row in r["rows"]))

	def test_item_fills_the_profiles_stock_item_once(self):
		p = self._mk("T-AUTO-ITEM")
		for code in ("T-AUTO-I1", "T-AUTO-I2"):
			if not frappe.db.exists("Item", code):
				frappe.get_doc({"doctype": "Item", "item_code": code, "item_name": code, "item_group": "All Item Groups", "stock_uom": "Nos"}).insert()
		first = frappe.get_doc("Item", "T-AUTO-I1"); first.profile = p.name; first.save()
		self.assertEqual(frappe.db.get_value("Profile", p.name, "item"), "T-AUTO-I1")
		second = frappe.get_doc("Item", "T-AUTO-I2"); second.profile = p.name; second.save()
		self.assertEqual(frappe.db.get_value("Profile", p.name, "item"), "T-AUTO-I1")
