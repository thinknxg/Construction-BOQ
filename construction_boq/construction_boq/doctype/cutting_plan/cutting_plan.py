import frappe
from frappe import _
from frappe.model.document import Document

from construction_boq.utils import cutting_plan


class CuttingPlan(Document):
	def validate(self):
		if bool(self.estimate) == bool(self.product_design):
			frappe.throw(_("Choose either an Estimate or a Product Design"))
		if self.status == "Released" and not self.is_new() and self.get_doc_before_save() and self.get_doc_before_save().status == "Released":
			frappe.throw(_("A released Cutting Plan cannot be edited. Cancel it first."))

	@frappe.whitelist()
	def generate(self):
		cutting_plan.generate(self)
		self.save()

	@frappe.whitelist()
	def release(self):
		cutting_plan.release(self)

	@frappe.whitelist()
	def cancel_plan(self):
		cutting_plan.cancel(self)

	@frappe.whitelist()
	def export(self, fmt="Generic CSV"):
		return cutting_plan.export(self, fmt)
