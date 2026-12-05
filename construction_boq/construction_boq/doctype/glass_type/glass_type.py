import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt


class GlassType(Document):
	def validate(self):
		for f in ("thickness_mm", "cost_per_sqm", "selling_rate_per_sqm", "wastage_percent", "processing_charge_per_sqm"):
			if flt(self.get(f)) < 0:
				frappe.throw(_("{0} cannot be negative").format(self.meta.get_label(f)))
