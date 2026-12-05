import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate


class ProfileSystem(Document):
	def validate(self):
		if self.effective_from and self.effective_to and getdate(self.effective_to) < getdate(self.effective_from):
			frappe.throw(_("Effective To cannot be before Effective From"))
