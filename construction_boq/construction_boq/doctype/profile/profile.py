import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt


class Profile(Document):
	def validate(self):
		sys_mat = frappe.db.get_value("Profile System", self.profile_system, "material_type")
		if sys_mat and sys_mat != self.material_type:
			frappe.throw(_("Profile System {0} is a {1} system; this profile is {2}").format(self.profile_system, sys_mat, self.material_type))
		if flt(self.stock_length) <= 0:
			frappe.throw(_("Standard Stock Length must be greater than zero"))
		for f in ("weight_per_metre", "cost_per_metre", "selling_rate_per_metre", "cutting_allowance_mm", "saw_kerf_mm", "waste_factor_percent"):
			if flt(self.get(f)) < 0:
				frappe.throw(_("{0} cannot be negative").format(self.meta.get_label(f)))
