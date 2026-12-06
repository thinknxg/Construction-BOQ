from frappe.tests import IntegrationTestCase


class IntegrationTestGlassEdgeProcess(IntegrationTestCase):
	def test_negative_rate_is_refused(self):
		import frappe
		d = frappe.get_doc({"doctype": "Glass Edge Process", "process_name": "Test Seam", "rate_per_m": -1})
		with self.assertRaises(frappe.ValidationError):
			d.insert()
