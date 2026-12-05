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
