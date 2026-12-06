import frappe
from frappe import _
from frappe.model.document import Document

from construction_boq.utils import glass_plan


class GlassCuttingPlan(Document):
	def validate(self):
		if bool(self.estimate) == bool(self.product_design):
			frappe.throw(_("Choose either an Estimate or a Product Design"))

	@frappe.whitelist()
	def generate(self):
		glass_plan.generate(self)
		self.save()

	@frappe.whitelist()
	def sheet_images(self):
		return glass_plan.sheet_images(self)

	@frappe.whitelist()
	def export(self):
		return glass_plan.export(self)
