import frappe
from frappe import _
from frappe.model.document import Document

from construction_boq.utils import works_profile


class WorksProfileTemplate(Document):
	def validate(self):
		works_profile.validate_template(self)

	def on_trash(self):
		# Estimates keep their own copy of everything; only the informational link is cleared.
		frappe.db.set_value("Estimate", {"works_profile_template": self.name}, "works_profile_template", None, update_modified=False)
