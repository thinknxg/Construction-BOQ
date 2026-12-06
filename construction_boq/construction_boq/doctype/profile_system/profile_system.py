import re

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, getdate

from construction_boq.utils import engineering_core as ec
from construction_boq.utils import formula

RESERVED = set(ec.BASE_VARS) | {"PW", "PH", "CW", "CI", "RI", "GW", "GH", "ML"} | set(formula.FUNCS)


class ProfileSystem(Document):
	def validate(self):
		if self.effective_from and self.effective_to and getdate(self.effective_to) < getdate(self.effective_from):
			frappe.throw(_("Effective To cannot be before Effective From"))
		self.validate_parameters()
		self.validate_rules()

	def validate_parameters(self):
		seen = set()
		for p in self.parameters:
			if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", p.param_name or ""):
				frappe.throw(_("Parameter row {0}: '{1}' is not a valid name").format(p.idx, p.param_name))
			if p.param_name in RESERVED:
				frappe.throw(_("Parameter row {0}: {1} is a reserved variable name").format(p.idx, p.param_name))
			if p.param_name in seen:
				frappe.throw(_("Parameter {0} is defined more than once").format(p.param_name))
			seen.add(p.param_name)

	def _check(self, expr, scope, label):
		try:
			formula.validate(expr, ec.allowed_names(scope, {p.param_name for p in self.parameters}))
		except formula.FormulaError as e:
			frappe.throw(_("{0}: {1}").format(label, str(e)))

	def validate_rules(self):
		for f in ("glass_width_formula", "glass_height_formula"):
			if self.get(f):
				self._check(self.get(f), "Glass", self.meta.get_label(f))
		seen = set()
		for g in self.glass_formulas:
			label = _("Glass formula row {0}").format(g.idx)
			key = (g.opening_type or "", g.glass_type or "")
			if key in seen:
				frappe.throw(_("{0}: another row already covers the same opening type and glass type").format(label))
			seen.add(key)
			self._check(g.width_formula, "Glass", label + " (width)")
			self._check(g.height_formula, "Glass", label + " (height)")
		for r in self.cutting_rules:
			label = _("Cutting rule row {0}").format(r.idx)
			self._check(r.qty_formula or "1", r.scope, label + " (qty)")
			self._check(r.length_formula, r.scope, label + " (length)")
			if r.opening_type and r.scope != "Panel":
				frappe.throw(_("{0}: an opening filter only applies to Panel rules").format(label))
			ps = frappe.db.get_value("Profile", r.profile, "profile_system")
			if ps and ps != self.name:
				frappe.throw(_("{0}: profile {1} belongs to system {2}").format(label, r.profile, ps))
		self.validate_glazing_rules()

	def validate_glazing_rules(self):
		for r in self.glazing_rules:
			label = _("Glazing rule row {0}").format(r.idx)
			if r.rule_type == "Beading":
				if not r.profile:
					frappe.throw(_("{0}: choose the Beading Profile").format(label))
				ps = frappe.db.get_value("Profile", r.profile, "profile_system")
				if ps and ps != self.name:
					frappe.throw(_("{0}: profile {1} belongs to system {2}").format(label, r.profile, ps))
				if flt(r.multiplier) != int(flt(r.multiplier)) or flt(r.multiplier) < 1:
					frappe.throw(_("{0}: the multiplier of beading must be a whole number of at least 1").format(label))
			else:
				if not r.item:
					frappe.throw(_("{0}: choose the Gasket Item").format(label))
				if flt(r.multiplier) <= 0:
					frappe.throw(_("{0}: the multiplier must be above 0").format(label))
