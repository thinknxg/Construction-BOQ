import frappe
from frappe import _
from frappe.model.document import Document

from construction_boq.utils import opening_rules


class OpeningType(Document):
	def validate(self):
		problems = opening_rules.validate_limits(self.as_dict())
		if problems:
			frappe.throw("<br>".join(_(p) for p in problems))
