import frappe
from frappe import _
from frappe.model.document import Document


class ProfileRemnant(Document):
	def validate(self):
		if (self.length_mm or 0) <= 0:
			frappe.throw(_("Length must be positive"))
