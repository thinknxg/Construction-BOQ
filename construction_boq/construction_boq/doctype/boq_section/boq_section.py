import frappe
from frappe.utils.nestedset import NestedSet


class BOQSection(NestedSet):
	nsm_parent_field = "parent_boq_section"

	def on_update(self):
		super(BOQSection, self).on_update()
