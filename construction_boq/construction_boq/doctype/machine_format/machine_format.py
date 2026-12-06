import frappe
from frappe import _
from frappe.model.document import Document

from construction_boq.utils import cnc_export, machine_format


class MachineFormat(Document):
	def validate(self):
		if self.format_name in cnc_export.ADAPTERS:
			frappe.throw(_("{0} is the name of a built-in format; choose another name").format(self.format_name))
		self.extension = (self.extension or "txt").lstrip(".").strip() or "txt"
		problems = machine_format.validate(self.as_dict())     # as_dict carries applies_to: glass formats are checked against the glass fields
		if problems:
			frappe.throw("<br>".join(problems), title=_("Format templates"))
