import frappe
from frappe import _
from frappe.model.document import Document


class BOQSettings(Document):
	def validate(self):
		groups = [r.item_group for r in self.get("estimate_quantity_rules") or []]
		dup = {g for g in groups if groups.count(g) > 1}
		if dup:
			frappe.throw(_("Estimate Quantity Rules: Item Group {0} has more than one rule").format(", ".join(sorted(dup))))
