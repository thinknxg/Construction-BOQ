import frappe
from frappe import _
from frappe.model.document import Document


class DrawingApproval(Document):
	def before_save(self):
		if not self.is_new():
			frappe.throw(_("A signed drawing approval cannot be changed. Ask the customer to sign again."))
