import frappe
from frappe import _
from frappe.model.document import Document


class CuttingRuleTemplate(Document):
	def validate(self):
		# Formulas may use a system's own parameters, so they are checked when the template is applied
		# (Profile System validation), not here.
		if not self.cutting_rules:
			frappe.throw(_("Add at least one cutting rule"))

	@frappe.whitelist()
	def apply_to_system(self, profile_system, replace=0):
		"""Copy this template's rules into a Profile System (by value). replace=1 clears its current rules first."""
		frappe.has_permission("Profile System", "write", profile_system, throw=True)
		system = frappe.get_doc("Profile System", profile_system)
		if self.material_type and system.material_type and self.material_type != system.material_type:
			frappe.throw(_("This template is for {0}, but {1} is a {2} system").format(self.material_type, system.name, system.material_type))
		if int(replace):
			system.set("cutting_rules", [])
		for r in self.cutting_rules:
			row = {k: r.get(k) for k in (f.fieldname for f in r.meta.fields) if k not in ("name", "owner", "creation", "modified", "modified_by", "parent", "parentfield", "parenttype", "idx", "docstatus")}
			system.append("cutting_rules", row)
		system.save()
		return len(self.cutting_rules)
