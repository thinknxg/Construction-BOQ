import frappe
from frappe import _
from frappe.model.document import Document


class Colour(Document):
	def validate(self):
		if (self.surcharge_percent or 0) < 0:
			frappe.throw(_("Surcharge cannot be negative"))
