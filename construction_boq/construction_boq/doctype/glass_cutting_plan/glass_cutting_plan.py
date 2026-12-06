import frappe
from frappe import _
from frappe.model.document import Document

from construction_boq.utils import glass_plan


class GlassCuttingPlan(Document):
	def validate(self):
		if bool(self.estimate) == bool(self.product_design):
			frappe.throw(_("Choose either an Estimate or a Product Design"))
		before = self.get_doc_before_save()
		if self.status == "Released" and before and before.status == "Released":
			frappe.throw(_("A released Glass Cutting Plan cannot be edited. Cancel it first."))

	@frappe.whitelist()
	def generate(self):
		glass_plan.generate(self)
		self.save()

	@frappe.whitelist()
	def release(self):
		glass_plan.release(self)

	@frappe.whitelist()
	def cancel_plan(self):
		glass_plan.cancel(self)

	@frappe.whitelist()
	def sheet_images(self):
		return glass_plan.sheet_images(self)

	@frappe.whitelist()
	def export(self, fmt="Generic CSV"):
		return glass_plan.export(self, fmt)

	@frappe.whitelist()
	def export_formats(self):
		return glass_plan.export_formats()
