import frappe
from frappe import _
from frappe.model.document import Document


class GlassRemnant(Document):
	def validate(self):
		if (self.width_mm or 0) <= 0 or (self.height_mm or 0) <= 0:
			frappe.throw(_("Width and height must be positive"))
