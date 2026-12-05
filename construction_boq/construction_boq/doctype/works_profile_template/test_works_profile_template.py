import frappe
from frappe.tests import IntegrationTestCase


def make_item(code, group):
	if not frappe.db.exists("Item Group", group):
		frappe.get_doc({"doctype": "Item Group", "item_group_name": group, "parent_item_group": "All Item Groups"}).insert()
	if not frappe.db.exists("Item", code):
		frappe.get_doc({"doctype": "Item", "item_code": code, "item_name": code, "item_group": group,
			"stock_uom": "Nos", "is_stock_item": 0, "is_sales_item": 1}).insert()
	return code


class IntegrationTestWorksProfileTemplate(IntegrationTestCase):
	def test_component_work_must_belong_to_template(self):
		a, b = make_item("WPT-WIN", "Finished Goods"), make_item("WPT-AL", "Aluminum")
		t = frappe.get_doc({"doctype": "Works Profile Template", "template_name": "WPT bad",
			"works": [{"work_title": a, "qty": 1}], "components": [{"work_title": "NOT-THERE", "item_code": b, "item_group": "Aluminum"}]})
		self.assertRaises(frappe.ValidationError, t.insert)

	def test_duplicate_group_rate_rejected(self):
		a = make_item("WPT-WIN", "Finished Goods")
		make_item("WPT-AL", "Aluminum")
		t = frappe.get_doc({"doctype": "Works Profile Template", "template_name": "WPT dup",
			"works": [{"work_title": a}], "item_group_rates": [{"item_group": "Aluminum", "rate": 1}, {"item_group": "Aluminum", "rate": 2}]})
		self.assertRaises(frappe.ValidationError, t.insert)
