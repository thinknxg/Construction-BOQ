# Copyright (c) 2026, Kreatao and Contributors
# See license.txt
"""Integration tests (need a Frappe site: bench --site <site> run-tests --app construction_boq)."""
import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import flt

from construction_boq.construction_boq.doctype.works_profile_template.test_works_profile_template import make_item

GROUPS = {"AL": "Aluminum", "GL": "Glass", "FG": "Fasteners & Gaskets", "SI": "Silicone"}


def setup_catalog():
	items = {"SW": make_item("T-SLIDING-WINDOW", "Finished Goods"), "FW": make_item("T-FIXED-WINDOW", "Finished Goods")}
	for k, g in GROUPS.items():
		items[k] = make_item("T-" + k, g)
	s = frappe.get_doc("BOQ Settings")
	s.set("estimate_quantity_rules", [
		{"item_group": GROUPS["FG"], "basis": "Total LM", "divisor": 1, "multiplier": 1},
		{"item_group": GROUPS["SI"], "basis": "Perimeter", "divisor": 4, "multiplier": 1},
	])
	s.save()
	return items


_COUNT = [0]


def make_template(items, name=None):
	_COUNT[0] += 1
	name = name or "T Windows {0}".format(_COUNT[0])
	comps = [{"work_title": items[w], "item_code": items[k], "item_group": GROUPS[k], "qty": 1} for w in ("SW", "FW") for k in GROUPS]
	return frappe.get_doc({
		"doctype": "Works Profile Template", "template_name": name,
		"item_group_rates": [{"item_group": GROUPS["AL"], "rate": 10}, {"item_group": GROUPS["GL"], "rate": 20},
			{"item_group": GROUPS["FG"], "rate": 2}, {"item_group": GROUPS["SI"], "rate": 8}],
		"works": [{"work_title": items["SW"], "profile_image": "/files/window.png"}, {"work_title": items["FW"]}],
		"components": comps,
	}).insert()


def make_estimate(items, template):
	est = frappe.new_doc("Estimate")
	est.project_title = "T Project"
	est.apply_template(template.name)
	for w, (width, height, qty) in {items["SW"]: (120, 100, 5), items["FW"]: (200, 150, 2)}.items():
		row = next(r for r in est.works if r.work_title == w)
		row.width, row.height, row.qty = width, height, qty
	return est.insert()


class IntegrationTestEstimate(IntegrationTestCase):
	def setUp(self):
		self.items = setup_catalog()
		self.template = make_template(self.items)
		self.est = make_estimate(self.items, self.template)

	def comp(self, work, key):
		return next(c for c in self.est.components if c.work_title == self.items[work] and c.item_group == GROUPS[key])

	def test_template_populates_works_components_images_and_rates(self):
		self.assertEqual(len(self.est.works), 2)
		self.assertEqual(len(self.est.components), 8)
		self.assertEqual(next(w for w in self.est.works if w.work_title == self.items["SW"]).profile_image, "/files/window.png")
		self.assertEqual(self.comp("SW", "AL").rate, 10)
		self.assertEqual(self.comp("FW", "GL").rate, 20)

	def test_total_lm_perimeter(self):
		sw = next(w for w in self.est.works if w.work_title == self.items["SW"])
		fw = next(w for w in self.est.works if w.work_title == self.items["FW"])
		self.assertEqual((sw.total_lm, sw.perimeter), (11.00, 4.40))
		self.assertEqual((fw.total_lm, fw.perimeter), (7.00, 7.00))

	def test_fasteners_and_silicone_qty_are_per_work_title(self):
		self.assertEqual(self.comp("SW", "FG").qty, 11.00)
		self.assertEqual(self.comp("SW", "SI").qty, 1.10)
		self.assertEqual(self.comp("FW", "FG").qty, 7.00)
		self.assertEqual(self.comp("FW", "SI").qty, 1.75)

	def test_qty_recalculates_when_dimensions_change(self):
		sw = next(w for w in self.est.works if w.work_title == self.items["SW"])
		sw.qty, sw.width = 2, 150
		self.est.save()
		self.assertEqual(self.comp("SW", "FG").qty, 5.00)  # (150*2+100*2)/100
		self.assertEqual(self.comp("SW", "SI").qty, 1.25)  # 2*(150+100)/100/4
		self.assertEqual(self.comp("FW", "FG").qty, 7.00)  # untouched

	def test_project_rate_edit_does_not_change_template(self):
		self.est.item_group_rates[0].rate = 99
		self.est.save()
		self.assertEqual(self.comp("SW", "AL").rate, 99)
		self.assertEqual(frappe.get_doc("Works Profile Template", self.template.name).item_group_rates[0].rate, 10)

	def test_manual_row_rate_is_kept_when_group_rate_changes(self):
		self.comp("SW", "GL").rate = 33
		self.est.save()
		self.est.item_group_rates[1].rate = 50
		self.est.save()
		self.assertEqual(self.comp("SW", "GL").rate, 33)
		self.assertEqual(self.comp("FW", "GL").rate, 50)

	def test_valuation_rate_never_changes_rate(self):
		frappe.db.set_value("Item", self.items["AL"], "valuation_rate", 777)
		self.est.reload()
		self.est.save()
		self.assertEqual(self.comp("SW", "AL").rate, 10)

	def test_work_without_title_takes_the_designs_finished_item(self):
		from construction_boq.construction_boq.doctype.product_design.test_product_design import make_design
		d = make_design()
		frappe.db.set_value("Product Design", d.name, "finished_item", self.items["SW"])
		e = frappe.get_doc({"doctype": "Estimate", "project_title": "fin item", "works": [{"product_design": d.name, "qty": 1}]})
		e.insert()
		self.assertEqual(e.works[0].work_title, self.items["SW"])

	def test_component_keeps_the_items_profile(self):
		if not frappe.db.exists("Material Type", "Aluminium"):
			frappe.get_doc({"doctype": "Material Type", "material_type": "Aluminium"}).insert()
		if not frappe.db.exists("Profile System", "T-EST-SYS"):
			frappe.get_doc({"doctype": "Profile System", "system_name": "T-EST-SYS", "material_type": "Aluminium"}).insert()
		if not frappe.db.exists("Profile", "T-EST-P1"):
			frappe.get_doc({"doctype": "Profile", "profile_code": "T-EST-P1", "profile_system": "T-EST-SYS", "material_type": "Aluminium", "stock_length": 6000}).insert()
		frappe.db.set_value("Item", self.items["AL"], "profile", "T-EST-P1")
		self.est.reload()
		self.est.save()
		self.assertEqual(self.comp("SW", "AL").profile, "T-EST-P1")

	def test_colour_amount_is_project_specific(self):
		if not frappe.db.exists("Colour", "t-polish"):
			frappe.get_doc({"doctype": "Colour", "colour_name": "t-polish", "estimate_amount": 7}).insert()
		c = self.comp("SW", "AL")
		c.colour = "t-polish"
		self.est.save()
		self.assertEqual(c.colour_amount, 7)  # default from master for a new colour
		c.colour_amount = 3
		self.est.save()
		self.assertEqual(c.colour_amount, 3)
		frappe.db.set_value("Colour", "t-polish", "estimate_amount", 50)
		self.est.save()
		self.assertEqual(c.colour_amount, 3)  # master change does not touch the project value
		amount = flt(c.qty) * (flt(c.rate) + 3)
		self.assertEqual(flt(c.amount), flt(amount))

	def test_new_rule_by_item_group_needs_no_code_change(self):
		s = frappe.get_doc("BOQ Settings")
		s.append("estimate_quantity_rules", {"item_group": GROUPS["GL"], "basis": "Area", "divisor": 1, "multiplier": 1})
		s.save()
		self.est.save()
		self.assertEqual(self.comp("SW", "GL").qty, 6.0)  # 1.2 x 1.0 x 5
		self.assertEqual(self.comp("FW", "GL").qty, 6.0)  # 2.0 x 1.5 x 2

	def test_work_linked_to_product_design_takes_its_size(self):
		from construction_boq.construction_boq.doctype.product_design.test_product_design import make_design
		d = make_design()
		d.approve()
		est = frappe.get_doc({"doctype": "Estimate", "project_title": "pd",
			"works": [{"work_title": self.items["SW"], "product_design": d.name, "qty": 2}]}).insert()
		w = est.works[0]
		self.assertEqual((w.width, w.height), (200, 150))
		self.assertEqual(w.total_lm, 7.00)  # (200*2 + 150*2) / 100

	def test_legacy_estimate_without_template_still_saves(self):
		est = frappe.get_doc({"doctype": "Estimate", "project_title": "legacy",
			"works": [{"work_title": self.items["SW"], "width": 100, "height": 100, "qty": 1}],
			"components": [{"work_title": self.items["SW"], "item_code": self.items["AL"], "qty": 2, "rate": 5}]}).insert()
		self.assertEqual(est.components[0].amount, 10)
		self.assertEqual(est.components[0].rate, 5)
