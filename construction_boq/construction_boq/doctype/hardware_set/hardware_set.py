import frappe
from frappe import _
from frappe.model.document import Document

from construction_boq.utils import engineering_core as ec
from construction_boq.utils import formula


class HardwareSet(Document):
	def validate(self):
		if not self.items:
			frappe.throw(_("A Hardware Set needs at least one item"))
		params = set(frappe.get_all("Profile System Parameter", filters={"parent": self.profile_system}, pluck="param_name"))
		for it in self.items:
			try:
				formula.validate(it.qty_formula or "1", ec.allowed_names("Panel", params))
			except formula.FormulaError as e:
				frappe.throw(_("Row {0}: {1}").format(it.idx, str(e)))
		dup = frappe.db.exists("Hardware Set", {"profile_system": self.profile_system, "opening_type": self.opening_type, "disabled": 0, "name": ["!=", self.name]})
		if dup and not self.disabled:
			frappe.throw(_("Hardware Set {0} already covers {1} for {2}. Disable one of them.").format(dup, self.opening_type, self.profile_system))
