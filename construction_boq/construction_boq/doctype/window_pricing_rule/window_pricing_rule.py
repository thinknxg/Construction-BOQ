import frappe
from frappe import _
from frappe.model.document import Document


class WindowPricingRule(Document):
	def validate(self):
		for f in ("wastage_percent", "overhead_percent", "margin_percent", "discount_percent", "tax_percent", "installation_rate_per_sqm", "installation_fixed"):
			if (self.get(f) or 0) < 0:
				frappe.throw(_("{0} cannot be negative").format(self.meta.get_label(f)))
		if (self.discount_percent or 0) > 100:
			frappe.throw(_("Discount % cannot exceed 100"))
