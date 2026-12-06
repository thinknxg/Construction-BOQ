import frappe
from frappe.tests import IntegrationTestCase


class IntegrationTestMachineFormat(IntegrationTestCase):
	def test_unknown_field_is_refused(self):
		d = frappe.get_doc({"doctype": "Machine Format", "format_name": "T-Fmt", "extension": "txt", "piece": "{nope}"})
		self.assertRaises(frappe.ValidationError, d.insert)

	def test_builtin_name_is_refused(self):
		d = frappe.get_doc({"doctype": "Machine Format", "format_name": "JSON", "extension": "txt", "piece": "{length_mm}"})
		self.assertRaises(frappe.ValidationError, d.insert)
