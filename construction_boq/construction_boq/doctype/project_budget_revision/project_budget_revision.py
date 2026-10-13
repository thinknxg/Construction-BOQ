from collections import defaultdict

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from construction_boq.utils.budget import cost_type_for_item, get_section_heads, get_usage, refresh_budget

TOLERANCE = 0.005


class ProjectBudgetRevision(Document):
	def validate(self):
		before = self.get_doc_before_save()
		self.previous_status = (before.status if before else None) or "Draft"
		budget = self.get_budget()
		self.project, self.company, self.currency = budget.project, budget.company, budget.currency
		if not self.revision_lines:
			self.load_current_targets(budget)
		self.sync_lines(budget)
		self.set_totals()

	# ------------------------------------------------------------ helpers --

	def get_budget(self):
		budget = frappe.get_doc("Project Budget", self.project_budget)
		if budget.docstatus != 1:
			frappe.throw(_("Project Budget {0} must be submitted before it can be revised").format(budget.name))
		return budget

	@frappe.whitelist()
	def load_current_targets(self, budget=None):
		budget = budget or self.get_budget()
		self.set("revision_lines", [])
		for line in budget.budget_lines:
			self.append("revision_lines", {
				"budget_head": line.budget_head, "cost_type": line.cost_type,
				"current_target": line.target_amount, "revised_target": line.target_amount,
			})
		self.sync_lines(budget)
		self.set_totals()

	def sync_lines(self, budget):
		"""Current targets always reflect the live budget while the revision is a draft."""
		current = {l.budget_head: flt(l.target_amount) for l in budget.budget_lines}
		seen = set()
		for row in self.revision_lines:
			if row.budget_head in seen:
				frappe.throw(_("Row {0}: Budget Head {1} appears more than once").format(row.idx, row.budget_head))
			seen.add(row.budget_head)
			if self.docstatus == 0:
				row.current_target = current.get(row.budget_head, 0.0)
				row.is_new_head = 0 if row.budget_head in current else 1
			usage = get_usage(budget.project, row.budget_head, budget.company, budget=budget.name)
			row.spent_to_date = usage["committed"] + usage["actual"]
			if flt(row.revised_target) < 0:
				frappe.throw(_("Row {0}: Revised target cannot be negative").format(row.idx))
			if flt(row.revised_target) + TOLERANCE < flt(row.spent_to_date):
				frappe.throw(_("Row {0}: {1} already has {2} committed or spent; the revised target cannot be lower").format(
					row.idx, row.budget_head, frappe.format_value(row.spent_to_date, {"fieldtype": "Currency"})),
					title=_("Below Spend"))
			row.change_amount = flt(row.revised_target) - flt(row.current_target)
			row.change_percent = (row.change_amount / flt(row.current_target) * 100.0) if flt(row.current_target) else (
				100.0 if row.change_amount else 0)

	def set_totals(self):
		self.current_total = sum(flt(r.current_target) for r in self.revision_lines)
		self.revised_total = sum(flt(r.revised_target) for r in self.revision_lines)
		self.net_change = self.revised_total - self.current_total
		self.total_increase = sum(flt(r.change_amount) for r in self.revision_lines if flt(r.change_amount) > 0)
		self.total_decrease = -sum(flt(r.change_amount) for r in self.revision_lines if flt(r.change_amount) < 0)
		self.net_change_percent = (self.net_change / self.current_total * 100.0) if self.current_total else 0
		if abs(self.total_increase) < TOLERANCE and abs(self.total_decrease) < TOLERANCE:
			self.revision_type = "No Change"
		elif abs(self.net_change) < TOLERANCE:
			self.revision_type = "Reallocation"
		else:
			self.revision_type = "Increase" if self.net_change > 0 else "Decrease"

	def validate_changes(self):
		if self.revision_type == "No Change":
			frappe.throw(_("The revision does not change any target"))
		if self.reason_category == "Reallocation" and self.revision_type != "Reallocation":
			frappe.throw(_("A Reallocation must be net zero: increases {0} vs decreases {1}").format(
				frappe.format_value(self.total_increase, {"fieldtype": "Currency"}),
				frappe.format_value(self.total_decrease, {"fieldtype": "Currency"})))

	def validate_transition(self):
		if self.previous_status == self.status:
			return
		if self.status == "Pending Approval":
			self.validate_changes()
			self.rejection_reason = None
		elif self.status == "Rejected" and not (self.rejection_reason or "").strip():
			frappe.throw(_("Enter the rejection reason before rejecting"))

	# ---------------------------------------------------------- lifecycle --

	def before_submit(self):
		self.validate_changes()
		budget = self.get_budget()
		self.revision_no = int(flt(budget.revision_no)) + 1
		self.approved_by = frappe.session.user

	def on_submit(self):
		self.apply_to_budget(reverse=False)

	def before_cancel(self):
		later = frappe.db.get_value("Project Budget Revision", {
			"project_budget": self.project_budget, "docstatus": 1, "revision_no": [">", self.revision_no]}, "name")
		if later:
			frappe.throw(_("Cancel the later revision {0} first; revisions are reverted newest-first").format(later))

	def on_cancel(self):
		self.apply_to_budget(reverse=True)

	def apply_to_budget(self, reverse):
		budget = frappe.get_doc("Project Budget", self.project_budget)
		lines = {l.budget_head: l for l in budget.budget_lines}

		for row in self.revision_lines:
			change = flt(row.change_amount)
			line = lines.get(row.budget_head)
			if not reverse:
				if line:
					line.target_amount = row.revised_target
					line.revised_change = flt(line.revised_change) + change
				else:
					budget.append("budget_lines", {
						"budget_head": row.budget_head, "cost_type": row.cost_type,
						"target_amount": row.revised_target, "original_target": 0, "revised_change": row.revised_target,
					})
			elif line:
				if row.is_new_head:
					budget.remove(line)
				else:
					line.target_amount = row.current_target
					line.revised_change = flt(line.revised_change) - change

		budget.total_target = sum(flt(l.target_amount) for l in budget.budget_lines)
		budget.total_revised_change = budget.total_target - flt(budget.original_total_target)
		if reverse:
			budget.revision_no = self.revision_no - 1
			budget.last_revised_on = frappe.db.get_value("Project Budget Revision", {
				"project_budget": budget.name, "docstatus": 1, "revision_no": budget.revision_no}, "revision_date")
		else:
			budget.revision_no = self.revision_no
			budget.last_revised_on = self.revision_date

		budget.flags.from_revision = True
		budget.flags.ignore_permissions = True
		budget.save()
		refresh_budget(budget.name)

	# ------------------------------------------------------- proposals --

	@frappe.whitelist()
	def propose_from_boq(self):
		"""Pull every submitted BOQ Revision of this project that is not yet in a submitted budget revision."""
		self.project = self.get_budget().project
		revs = self.get_pending_boq_revisions()
		if not revs:
			frappe.throw(_("No submitted BOQ Revision is waiting for this project"))
		self.load_current_targets()
		deltas, unmapped = defaultdict(float), 0.0
		for name in revs:
			d, u = self.boq_revision_deltas(name)
			for head, amt in d.items():
				deltas[head] += amt
			unmapped += u

		rows = {r.budget_head: r for r in self.revision_lines}
		for head, delta in deltas.items():
			row = rows.get(head) or self.append("revision_lines", {"budget_head": head, "current_target": 0, "revised_target": 0})
			row.revised_target = flt(row.revised_target) + delta

		self.boq_revision = revs[-1]
		if not self.reason_category:
			self.reason_category = "Design Change"
		self.sync_lines(self.get_budget())
		self.set_totals()
		frappe.msgprint(_("Applied BOQ Revisions: {0}").format(", ".join(revs)), indicator="green")
		if unmapped:
			frappe.msgprint(_("{0} of BOQ variance has no budget head (set heads on the BOQ Sections) and was not proposed").format(
				frappe.format_value(unmapped, {"fieldtype": "Currency"})), indicator="orange")

	def get_pending_boq_revisions(self):
		boqs = frappe.db.sql_list("select name from `tabBOQ` b where b.docstatus=1 and coalesce(nullif(b.sub_project_link, ''), b.project)=%s", self.project)
		if not boqs:
			return []
		done = set(frappe.get_all("Project Budget Revision", filters={
			"docstatus": 1, "project_budget": self.project_budget, "boq_revision": ["is", "set"]}, pluck="boq_revision"))
		revs = frappe.get_all("BOQ Revision", filters={"docstatus": 1, "boq": ["in", boqs]},
			pluck="name", order_by="creation asc")
		return [r for r in revs if r not in done]

	def boq_revision_deltas(self, boq_revision):
		rev = frappe.get_doc("BOQ Revision", boq_revision)
		boq = frappe.get_doc("BOQ", rev.boq)
		sections_by_item = {}
		for row in boq.boq_items:
			sections_by_item.setdefault(row.item_code, (row.work_section, row.budget_head))
		deltas, unmapped = defaultdict(float), 0.0
		for change in rev.boq_revision_items:
			delta = flt(change.amount_variance)
			if not delta:
				continue
			section, override = sections_by_item.get(change.item_code, (None, None))
			heads = get_section_heads(section)
			head = heads.get(cost_type_for_item(change.item_code)) or override or heads.get("default")
			if head:
				deltas[head] += delta
			else:
				unmapped += delta
		return deltas, unmapped

