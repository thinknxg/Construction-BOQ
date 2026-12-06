import frappe
from frappe import _
from frappe.model.document import Document


class FabricationRule(Document):
	def validate(self):
		if (self.rate or 0) < 0:
			frappe.throw(_("Rate cannot be negative"))
		if self.basis != "Per Panel":
			self.opening_type = None
