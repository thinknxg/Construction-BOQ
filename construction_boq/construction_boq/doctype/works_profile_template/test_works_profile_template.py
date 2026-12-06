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


class IntegrationTestProjectRates(IntegrationTestCase):
	"""Labour / Transport / Colour rates: copied from the template, then owned by each Estimate."""

	def _template(self, name, labour, transport):
		a = make_item("WPT-WIN", "Finished Goods")
		return frappe.get_doc({"doctype": "Works Profile Template", "template_name": name, "labour_rate": labour, "transport_rate": transport,
			"works": [{"work_title": a, "width": 100, "height": 100, "qty": 1}, {"work_title": make_item("WPT-WIN2", "Finished Goods"), "qty": 1}]}).insert()

	def _estimate(self, template):
		est = frappe.get_doc({"doctype": "Estimate", "project_title": "rates test"})
		est.apply_template(template.name)
		return est.insert()

	def test_template_rates_apply_to_every_work_row(self):
		t = self._template("WPT rates", 150, 90)
		est = self._estimate(t)
		self.assertEqual((est.labour_rate, est.transport_rate), (150, 90))
		self.assertTrue(all(w.labour_rate == 150 and w.transport_rate == 90 for w in est.works))

	def test_project_override_is_local(self):
		t = self._template("WPT rates 2", 150, 90)
		a, b = self._estimate(t), self._estimate(t)
		a.labour_rate = 200
		a.save()
		self.assertTrue(all(w.labour_rate == 200 for w in a.works))
		b.reload()
		self.assertTrue(all(w.labour_rate == 150 for w in b.works))      # project B untouched
		self.assertEqual(frappe.db.get_value("Works Profile Template", t.name, "labour_rate"), 150)  # template untouched
		c = self._estimate(t)                                              # a later project still starts from the template
		self.assertEqual(c.labour_rate, 150)
		a.reload()
		self.assertEqual(a.labour_rate, 200)

	def test_saving_without_changing_the_project_rate_keeps_row_edits(self):
		est = self._estimate(self._template("WPT rates 3", 150, 90))
		est.works[0].labour_rate = 110
		est.save()
		est.reload()
		self.assertEqual((est.works[0].labour_rate, est.works[1].labour_rate), (110, 150))

	def test_colour_rate_copied_and_independent(self):
		v = "WPT-VAR"
		if not frappe.db.exists("Colour", v):
			frappe.get_doc({"doctype": "Colour", "colour_name": v, "estimate_amount": 10}).insert()
		a_item, b_item = make_item("WPT-WIN", "Finished Goods"), make_item("WPT-AL", "Aluminum")
		t = frappe.get_doc({"doctype": "Works Profile Template", "template_name": "WPT colour", "works": [{"work_title": a_item}],
			"colour_rates": [{"colour": v, "amount": 55}], "components": [{"work_title": a_item, "item_code": b_item, "item_group": "Aluminum", "qty": 1, "colour": v}]}).insert()
		est = frappe.get_doc({"doctype": "Estimate", "project_title": "colour test"})
		est.apply_template(t.name)
		est.insert()
		self.assertEqual(est.components[0].colour_amount, 55)   # project rate beats the master (10)
		est.colour_rates[0].amount = 70
		est.save()
		self.assertEqual(est.components[0].colour_amount, 70)
		self.assertEqual(frappe.db.get_value("Works Profile Template Colour Rate", {"parent": t.name}, "amount"), 55)
		est.components[0].colour_amount = 33                      # hand-priced: sticks
		est.save()
		est.colour_rates[0].amount = 90
		est.save()
		self.assertEqual(est.components[0].colour_amount, 33)

	def test_duplicate_colour_rate_rejected(self):
		v = "WPT-DUP"
		if not frappe.db.exists("Colour", v):
			frappe.get_doc({"doctype": "Colour", "colour_name": v}).insert()
		a_item = make_item("WPT-WIN2", "Finished Goods")
		t = frappe.get_doc({"doctype": "Works Profile Template", "template_name": "WPT dup colour", "works": [{"work_title": a_item}],
			"colour_rates": [{"colour": v, "amount": 5}, {"colour": v, "amount": 6}]})
		self.assertRaises(frappe.ValidationError, t.insert)

	def test_negative_rates_rejected(self):
		t = self._template("WPT neg", 150, 90)
		t.labour_rate = -1
		self.assertRaises(frappe.ValidationError, t.save)
