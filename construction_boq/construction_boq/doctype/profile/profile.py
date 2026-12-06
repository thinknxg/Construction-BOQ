import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt


class Profile(Document):
	def validate(self):
		self.profile_code = (self.profile_code or "").strip()
		dup = frappe.db.sql("select name from `tabProfile` where lower(name) = %s and name != %s", (self.profile_code.lower(), "" if self.is_new() else self.name))
		if dup:
			frappe.throw(_("Profile {0} already exists").format(dup[0][0]))
		sys_mat = frappe.db.get_value("Profile System", self.profile_system, "material_type")
		if sys_mat and sys_mat != self.material_type:
			frappe.throw(_("Profile System {0} is a {1} system; this profile is {2}").format(self.profile_system, sys_mat, self.material_type))
		if flt(self.stock_length) <= 0:
			frappe.throw(_("Standard Stock Length must be greater than zero"))
		for f in ("weight_per_metre", "cost_per_metre", "selling_rate_per_metre", "cutting_allowance_mm", "saw_kerf_mm", "waste_factor_percent"):
			if flt(self.get(f)) < 0:
				frappe.throw(_("{0} cannot be negative").format(self.meta.get_label(f)))

	def on_trash(self):
		n = frappe.db.count("Item", {"profile": self.name, "name": ["!=", self.item or ""], "is_profile": 0}) if frappe.get_meta("Item").has_field("profile") else 0
		if n:
			frappe.throw(_("Profile {0} is linked to {1} Item(s) and cannot be deleted. Disable it instead, or clear it on those Items first.").format(self.name, n), frappe.LinkExistsError)
