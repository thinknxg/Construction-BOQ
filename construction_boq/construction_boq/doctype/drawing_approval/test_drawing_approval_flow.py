"""Site-level flow: costing with colour / surface treatment surcharges, quotation from a cost sheet, portal drawing sign-off, print output."""
import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import flt

from construction_boq.construction_boq.doctype.profile_system.test_profile_system_rules import _item, system_with_rules


def make_priced_design():
	d = system_with_rules()
	if not frappe.db.exists("Glass Type", "T-GL6"):
		frappe.get_doc({"doctype": "Glass Type", "glass_type_name": "T-GL6", "thickness_mm": 6, "item": _item("T-ITEM-T-GL6", "Square Meter")}).insert()
	d.default_glass_type = "T-GL6"
	d.save()
	for prof in ("T-FR", "T-SA"):
		frappe.db.set_value("Profile", prof, "item", _item("T-ITEM-" + prof, "Meter"))
	if not frappe.db.exists("Price List", "T-Standard"):
		frappe.get_doc({"doctype": "Price List", "price_list_name": "T-Standard", "selling": 1, "currency": frappe.db.get_default("currency") or "USD"}).insert()
	for code in ("T-ITEM-T-FR", "T-ITEM-T-SA", "T-ITEM-T-GL6"):
		if not frappe.db.exists("Item Price", {"item_code": code, "price_list": "T-Standard"}):
			frappe.get_doc({"doctype": "Item Price", "item_code": code, "price_list": "T-Standard", "price_list_rate": 10}).insert()
	d.approve()
	return d


class IntegrationTestCostingToQuotation(IntegrationTestCase):
	def setUp(self):
		self.design = make_priced_design()
		for dt, key, vals in (("Colour", "colour_name", {"surcharge_type": "Amount", "surcharge_amount": 12.5}),
				("Surface Treatment", "treatment_name", {"surcharge_type": "Percent", "surcharge_percent": 10})):
			name = "_T " + dt
			if not frappe.db.exists(dt, name):
				frappe.get_doc(dict({"doctype": dt, key: name}, **vals)).insert()

	def sheet(self, **kw):
		pc = frappe.get_doc(dict({"doctype": "Product Costing", "product_design": self.design.name, "price_list": "T-Standard", "qty": 2}, **kw))
		pc.insert()
		pc.calculate()
		return pc

	def test_colour_amount_and_treatment_percent_both_priced(self):
		plain = self.sheet()
		coated = self.sheet(colour="_T Colour", surface_treatment="_T Surface Treatment")
		profile_cost = sum(flt(r.amount) for r in coated.rows if str(r.source).startswith("Profile"))
		self.assertAlmostEqual(flt(coated.colour_surcharge), round(profile_cost * 0.10 + 12.5, 2), 2)
		self.assertGreater(coated.net_price, plain.net_price)

	def test_quotation_from_cost_sheet(self):
		from construction_boq.utils.estimate_quotation import make_quotation_from_costing
		pc = self.sheet()
		q = make_quotation_from_costing(pc.name)
		self.assertEqual(q.product_costing, pc.name)
		self.assertEqual(flt(q.items[0].rate), flt(pc.net_price))
		self.assertEqual(q.items[0].qty, 2)
		self.assertEqual(q.items[0].product_design, self.design.name)

	def test_uncalculated_sheet_cannot_start_a_quotation(self):
		from construction_boq.utils.estimate_quotation import make_quotation_from_costing
		pc = frappe.get_doc({"doctype": "Product Costing", "product_design": self.design.name, "price_list": "T-Standard", "qty": 1}).insert()
		self.assertRaises(frappe.ValidationError, make_quotation_from_costing, pc.name)

	def test_bar_costing_setting_reaches_the_bom(self):
		from construction_boq.utils import product_costing
		frappe.db.set_value("Item", "T-ITEM-T-SA", "stock_uom", "Nos")
		try:
			frappe.db.set_single_value("BOQ Settings", "bar_costing", "Whole bars")
			whole = {r["item_code"]: r["qty"] for r in product_costing.materials_for_design(self.design.name)}["T-ITEM-T-SA"]
			frappe.db.set_single_value("BOQ Settings", "bar_costing", "Length used")
			used = {r["item_code"]: r["qty"] for r in product_costing.materials_for_design(self.design.name)}["T-ITEM-T-SA"]
		finally:
			frappe.db.set_single_value("BOQ Settings", "bar_costing", "Whole bars")
			frappe.db.set_value("Item", "T-ITEM-T-SA", "stock_uom", "Meter")
		self.assertEqual(whole, round(whole))
		self.assertLess(used, whole + 1e-9)
		self.assertNotEqual(used, whole)

	def test_print_formats_are_thinknxg_branded(self):
		pc = self.sheet()
		html = frappe.get_print("Product Costing", pc.name, "Product Costing Sheet")
		self.assertIn("thinkNXG", html)
		self.assertIn("Powered by thinkNXG", html)
		self.assertNotIn("ERPNext", html)
