import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt


class GlassEdgeProcess(Document):
	def validate(self):
		if flt(self.rate_per_m) < 0:
			frappe.throw(_("Rate per Metre cannot be negative"))
