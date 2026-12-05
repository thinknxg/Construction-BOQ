import frappe
from frappe.model.document import Document

from construction_boq.utils import product_costing


class ProductCosting(Document):
	def before_insert(self):
		s = frappe.get_single("BOQ Settings")
		if self.overhead_percent in (None, ""):
			self.overhead_percent = s.get("default_overhead_percent")
		if self.margin_percent in (None, ""):
			self.margin_percent = s.get("default_margin_percent")

	@frappe.whitelist()
	def calculate(self):
		product_costing.calculate(self)
		self.save()
