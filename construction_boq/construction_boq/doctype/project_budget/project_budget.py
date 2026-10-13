from collections import defaultdict

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from construction_boq.utils.budget import (
	get_head_accounts,
	get_section_heads,
	get_shared_accounts,
	refresh_budget,
)


def _existing_budget(doc):
    """Another submitted budget for the same project and scope (the base scope, or the same Project Revision)."""
    if not frappe.db.has_column("Project Budget", "project_revision"):
        return frappe.db.get_value("Project Budget", {"project": doc.project, "docstatus": 1, "name": ["!=", doc.name]}, "name")
    rows = frappe.db.sql(
        """select name from `tabProject Budget` where project = %s and docstatus = 1 and name != %s
        and ifnull(project_revision, '') = %s limit 1""",
        (doc.project, doc.name, doc.get("project_revision") or ""))
    return rows[0][0] if rows else None


class ProjectBudget(Document):
	def validate(self):
		self.main_project = frappe.db.get_value("Project", self.project, "parent_project") if self.project else None
		self.validate_thresholds()
		self.validate_lines()
		self.set_target_total()

	def validate_thresholds(self):
		if flt(self.warn_threshold_percent) > flt(self.stop_threshold_percent):
			frappe.throw(_("Warn threshold cannot be higher than the stop threshold"))

	def validate_lines(self):
		seen = set()
		for line in self.budget_lines:
			if line.budget_head in seen:
				frappe.throw(_("Row {0}: Budget Head {1} appears more than once").format(line.idx, line.budget_head))
			seen.add(line.budget_head)
			if flt(line.target_amount) < 0:
				frappe.throw(_("Row {0}: Target cannot be negative").format(line.idx))

	def shared_account_note(self):
		"""Shared accounts are allowed: GL entries are split by the Budget Head accounting dimension."""
		heads = [l.budget_head for l in self.budget_lines]
		shared = sorted(get_shared_accounts(heads, self.company))
		if not shared:
			return
		owners = {a: [h for h in heads if a in get_head_accounts(h, self.company)] for a in shared}
		rows = "".join("<li>{0}: {1}</li>".format(frappe.bold(a), ", ".join(owners[a])) for a in shared)
		frappe.msgprint(
			_("These accounts are shared between budget heads:<ul>{0}</ul>"
			  "Spend on them is attributed using the <b>Budget Head</b> set on each transaction line "
			  "(it flows into the GL as an accounting dimension). Untagged entries on a shared account "
			  "can't be attributed and are reported as <b>Unattributed</b> instead of being double-counted.").format(rows),
			title=_("Shared Accounts"), indicator="blue")

	def set_target_total(self):
		self.total_target = sum(flt(l.target_amount) for l in self.budget_lines)

	def before_submit(self):
		existing = _existing_budget(self)
		if existing:
			frappe.throw(_("Project {0} already has an active budget ({1}). Cancel or amend it instead.").format(
				self.project, existing))
		if not self.budget_lines:
			frappe.throw(_("Add at least one budget line"))
		self.shared_account_note()

	def on_submit(self):
		for line in self.budget_lines:
			line.db_set({"original_target": line.target_amount, "revised_change": 0})
		self.db_set({"original_total_target": self.total_target, "total_revised_change": 0, "revision_no": 0})
		refresh_budget(self.name)

	def before_update_after_submit(self):
		"""Targets on a submitted budget change only through an approved Project Budget Revision."""
		if self.flags.from_revision:
			return
		before = self.get_doc_before_save()
		if not before:
			return
		old = {l.budget_head: flt(l.target_amount) for l in before.budget_lines}
		new = {l.budget_head: flt(l.target_amount) for l in self.budget_lines}
		if old != new:
			frappe.throw(_("Budget lines on a submitted budget can only be changed through a Project Budget Revision"),
						 title=_("Use a Budget Revision"))

	@frappe.whitelist()
	def make_revision(self):
		if self.docstatus != 1:
			frappe.throw(_("Only a submitted budget can be revised"))
		open_rev = frappe.db.get_value("Project Budget Revision",
									   {"project_budget": self.name, "docstatus": 0, "status": ["!=", "Rejected"]}, "name")
		if open_rev:
			frappe.throw(_("Revision {0} is still open for this budget").format(open_rev))
		rev = frappe.new_doc("Project Budget Revision")
		rev.project_budget = self.name
		rev.project = self.project
		rev.company = self.company
		rev.currency = self.currency
		rev.load_current_targets()
		return rev.as_dict()

	@frappe.whitelist()
	def allocate_from_boq(self):
		"""Split each BOQ line's cost components onto its Work Section's budget heads."""
		if not self.boq:
			frappe.throw(_("Select a BOQ first"))
		boq = frappe.get_doc("BOQ", self.boq)
		if boq.project and self.project and boq.project != self.project:
			frappe.throw(_("BOQ {0} belongs to project {1}").format(boq.name, boq.project))
		if (boq.get("project_revision") or "") != (self.get("project_revision") or ""):
			frappe.throw(_("BOQ {0} belongs to a different scope (Project Revision) than this budget").format(boq.name))

		totals = defaultdict(float)
		unallocated = 0.0
		for item in boq.boq_items:
			heads = get_section_heads(item.work_section)
			qty = flt(item.quantity)
			components = {
				"Material": flt(item.material_cost), "Labour": flt(item.labour_cost),
				"Equipment": flt(item.equipment_cost), "Subcontractor": flt(item.subcontract_cost),
				"Overhead": flt(item.overhead),
			}
			if any(components.values()):
				parts = [(ctype, unit * qty) for ctype, unit in components.items() if unit]
			else:
				parts = [("Material", flt(item.amount))]

			for ctype, amount in parts:
				head = heads.get(ctype) or item.budget_head or heads.get("default")
				if head:
					totals[head] += amount
				else:
					unallocated += amount

		self.set("budget_lines", [])
		for head, amount in sorted(totals.items()):
			self.append("budget_lines", {"budget_head": head, "target_amount": amount})
		self.unallocated_amount = unallocated
		self.set_target_total()

		if unallocated:
			frappe.msgprint(_("{0} of BOQ cost has no budget head. Set budget heads on the BOQ Sections and allocate again.").format(
				frappe.format_value(unallocated, {"fieldtype": "Currency"})), indicator="orange")

	@frappe.whitelist()
	def refresh_figures(self):
		if self.docstatus != 1:
			frappe.throw(_("Submit the budget to track live figures"))
		refresh_budget(self.name)
		return True
