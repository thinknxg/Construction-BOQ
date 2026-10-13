"""
Project Budgeting & Cost Control engine.

Figures per (project, budget head):
  target     - Project Budget Line.target_amount (submitted Project Budget)
  requested  - open purchase Material Requests not yet converted to POs
  committed  - submitted, non-closed Purchase Orders, net of the part already invoiced
  actual     - GL Entries tagged with the project on the head's expense accounts
  remaining  - target - committed - actual

`committed` is net of billed amounts and `actual` comes from the GL, so an
invoiced PO line moves from committed to actual instead of being counted twice.
Requested is shown for visibility and only counts toward the projection when
the document being checked is itself a Material Request.
"""
import json
from collections import defaultdict

import frappe
from frappe import _
from frappe.utils import flt, fmt_money, now_datetime

SECTION_HEAD_FIELDS = {
	"Material": "material_budget_head",
	"Labour": "labour_budget_head",
	"Equipment": "equipment_budget_head",
	"Subcontractor": "subcontract_budget_head",
	"default": "budget_head",
}


# ------------------------------------------------------------ head resolution

def get_section_heads(section):
	"""Budget heads for a BOQ Section; blank fields inherit from ancestors."""
	heads = {}
	visited = set()
	while section and section not in visited and len(heads) < len(SECTION_HEAD_FIELDS):
		visited.add(section)
		row = frappe.db.get_value(
			"BOQ Section", section,
			list(SECTION_HEAD_FIELDS.values()) + ["parent_boq_section"], as_dict=True,
		)
		if not row:
			break
		for key, field in SECTION_HEAD_FIELDS.items():
			if key not in heads and row.get(field):
				heads[key] = row.get(field)
		section = row.parent_boq_section
	return heads


def cost_type_for_item(item_code):
	"""Stock items are Material; services / non-stock lines are treated as Subcontractor."""
	if not item_code:
		return "Material"
	return "Material" if frappe.get_cached_value("Item", item_code, "is_stock_item") else "Subcontractor"


def resolve_budget_head(boq_item_row, cost_type="Material"):
	if not boq_item_row:
		return None
	bi = frappe.db.get_value("BOQ Item", boq_item_row, ["budget_head", "work_section"], as_dict=True)
	if not bi:
		return None
	heads = get_section_heads(bi.work_section)
	return heads.get(cost_type) or bi.budget_head or heads.get("default")


# --------------------------------------------------------- figure computation

def _has_scope_column(doctype):
	return frappe.db.has_column(doctype, "project_revision")


def _scope_condition(alias, doctype, revision):
	"""SQL for a scope: the base scope is everything untagged, a Project Revision is everything tagged with it."""
	if not _has_scope_column(doctype):
		return "1=0" if revision else "1=1"
	if revision:
		return "{0}.project_revision = %(revision)s".format(alias)
	return "ifnull({0}.project_revision, '') = ''".format(alias)


def get_budget_revision(budget):
	if not budget or not _has_scope_column("Project Budget"):
		return None
	return frappe.db.get_value("Project Budget", budget, "project_revision")


def get_active_budget(project, revision=None):
	if not project:
		return None
	if not _has_scope_column("Project Budget"):
		return frappe.db.get_value("Project Budget", {"project": project, "docstatus": 1}, "name", order_by="creation desc")
	rows = frappe.db.sql(
		"""select name from `tabProject Budget` where project = %s and docstatus = 1
		and ifnull(project_revision, '') = %s order by creation desc limit 1""",
		(project, revision or ""))
	return rows[0][0] if rows else None


def get_head_accounts(head, company=None):
	rows = frappe.get_all(
		"Budget Head Account",
		filters={"parent": head, "parenttype": "Budget Head"},
		fields=["account", "company"],
	)
	return [r.account for r in rows if not company or not r.company or r.company == company]


def get_budget_heads(budget):
	if not budget:
		return []
	return frappe.get_all("Project Budget Line", filters={"parent": budget, "parenttype": "Project Budget"},
						  pluck="budget_head")


def get_shared_accounts(heads, company):
	"""Accounts mapped to more than one of the given heads."""
	owners = defaultdict(set)
	for head in heads:
		for account in get_head_accounts(head, company):
			owners[account].add(head)
	return {account for account, owner_heads in owners.items() if len(owner_heads) > 1}


def has_budget_head_dimension():
	"""True once the 'Budget Head' Accounting Dimension has added budget_head to GL Entry."""
	return frappe.db.has_column("GL Entry", "budget_head")


def _gl_sum(conditions, values):
	res = frappe.db.sql(
		"select sum(gle.debit - gle.credit) from `tabGL Entry` gle "
		"where gle.project=%(project)s and gle.company=%(company)s and gle.is_cancelled=0 and " + conditions,
		values,
	)
	return flt(res[0][0]) if res else 0.0


def get_actual(project, head, company, budget=None, revision=None):
	"""
	Actual spend for one head in one scope (the project's base scope, or one Project Revision).
	An account may be shared by several heads:

	- GL entries tagged with this Budget Head (accounting dimension) count here when posted to any
	  account mapped in the budget: the tag is explicit, so it wins even on another head's account.
	  (If no budget context / no mapped accounts: this head's accounts, else any Expense account.)
	- Untagged entries count here only on accounts exclusive to this head within the budget.
	- Untagged entries on shared accounts are ambiguous; see get_unattributed().
	Together these count every relevant GL amount exactly once.
	"""
	if revision is None and budget:
		revision = get_budget_revision(budget)
	revision = revision or ""
	scope = _scope_condition("gle", "GL Entry", revision)
	accounts = get_head_accounts(head, company)
	heads = get_budget_heads(budget) if budget else []
	shared = get_shared_accounts(heads, company) if heads else set()
	exclusive = [a for a in accounts if a not in shared]
	values = {"project": project, "company": company, "head": head, "revision": revision}
	total = 0.0

	if has_budget_head_dimension():
		tagged_accounts = sorted({a for h in heads for a in get_head_accounts(h, company)} | set(accounts))
		if tagged_accounts:
			values["accounts"] = tuple(tagged_accounts)
			total += _gl_sum("gle.budget_head=%(head)s and gle.account in %(accounts)s and " + scope, values)
		else:
			total += _gl_sum("gle.budget_head=%(head)s and gle.account in "
							 "(select name from `tabAccount` where root_type='Expense') and " + scope, values)
		untagged = "ifnull(gle.budget_head, '')=''"
	else:
		untagged = "1=1"  # dimension not set up yet: account mapping only

	if exclusive:
		values["exclusive"] = tuple(exclusive)
		total += _gl_sum(untagged + " and gle.account in %(exclusive)s and " + scope, values)
	return total


def get_unattributed(project, company, budget, revision=None):
	"""Untagged spend on accounts shared between heads: can't be assigned, so not counted anywhere."""
	if revision is None:
		revision = get_budget_revision(budget)
	revision = revision or ""
	shared = get_shared_accounts(get_budget_heads(budget), company)
	if not shared:
		return 0.0
	untagged = "ifnull(gle.budget_head, '')=''" if has_budget_head_dimension() else "1=1"
	scope = _scope_condition("gle", "GL Entry", revision)
	return _gl_sum(untagged + " and gle.account in %(shared)s and " + scope,
				   {"project": project, "company": company, "shared": tuple(shared), "revision": revision})


def get_committed(project, head, exclude=None, revision=None):
	scope = _scope_condition("c", "Purchase Order Item", revision or "")
	res = frappe.db.sql(
		"""select sum(c.base_net_amount * greatest(1 - ifnull(c.billed_amt, 0) / nullif(c.amount, 0), 0))
		from `tabPurchase Order Item` c
		inner join `tabPurchase Order` p on p.name = c.parent
		where p.docstatus = 1 and p.status != 'Closed'
			and c.project = %(project)s and c.budget_head = %(head)s and p.name != %(exclude)s and """ + scope,
		{"project": project, "head": head, "exclude": exclude or "", "revision": revision or ""},
	)
	return flt(res[0][0]) if res else 0.0


def get_requested(project, head, exclude=None, revision=None):
	scope = _scope_condition("c", "Material Request Item", revision or "")
	res = frappe.db.sql(
		"""select sum(c.amount * greatest(1 - ifnull(c.ordered_qty, 0) / nullif(c.stock_qty, 0), 0))
		from `tabMaterial Request Item` c
		inner join `tabMaterial Request` p on p.name = c.parent
		where p.docstatus = 1 and p.material_request_type = 'Purchase'
			and p.status not in ('Stopped', 'Cancelled')
			and c.project = %(project)s and c.budget_head = %(head)s and p.name != %(exclude)s and """ + scope,
		{"project": project, "head": head, "exclude": exclude or "", "revision": revision or ""},
	)
	return flt(res[0][0]) if res else 0.0


def get_usage(project, head, company, exclude=None, budget=None, revision=None):
	if revision is None and budget:
		revision = get_budget_revision(budget)
	return {
		"requested": get_requested(project, head, exclude, revision),
		"committed": get_committed(project, head, exclude, revision),
		"actual": get_actual(project, head, company, budget=budget, revision=revision),
	}


def status_for(percent, warn, stop):
	if percent >= flt(stop or 100):
		return "Overrun"
	if percent >= flt(warn or 90):
		return "Warning"
	return "Within Budget"


# ------------------------------------------------------------------- refresh

def refresh_budget(budget_name):
	"""Recompute live figures on a submitted Project Budget (rows are allow_on_submit)."""
	budget = frappe.get_doc("Project Budget", budget_name)
	totals = defaultdict(float)
	for line in budget.budget_lines:
		usage = get_usage(budget.project, line.budget_head, budget.company, budget=budget.name)
		target = flt(line.target_amount)
		spent = usage["committed"] + usage["actual"]
		percent = (spent / target * 100.0) if target else (100.0 if spent else 0.0)
		values = {
			"requested_amount": usage["requested"],
			"committed_amount": usage["committed"],
			"actual_amount": usage["actual"],
			"remaining_amount": target - spent,
			"utilised_percent": percent,
			"budget_status": status_for(percent, budget.warn_threshold_percent, budget.stop_threshold_percent),
		}
		frappe.db.set_value("Project Budget Line", line.name, values, update_modified=False)
		totals["target"] += target
		totals["requested"] += usage["requested"]
		totals["committed"] += usage["committed"]
		totals["actual"] += usage["actual"]

	spent = totals["committed"] + totals["actual"]
	frappe.db.set_value("Project Budget", budget.name, {
		"total_target": totals["target"],
		"total_requested": totals["requested"],
		"total_committed": totals["committed"],
		"total_actual": totals["actual"],
		"total_remaining": totals["target"] - spent,
		"utilised_percent": (spent / totals["target"] * 100.0) if totals["target"] else 0,
		"unattributed_actual": get_unattributed(budget.project, budget.company, budget.name),
		"last_refreshed": now_datetime(),
	}, update_modified=False)


def refresh_all_budgets():
	"""Hourly scheduler job."""
	for name in frappe.get_all("Project Budget", filters={"docstatus": 1}, pluck="name"):
		try:
			refresh_budget(name)
		except Exception:
			frappe.log_error(title=f"Project Budget refresh failed: {name}")
	frappe.db.commit()


# ------------------------------------------------------------- doc handling

def _line_amount(doc, item):
	if doc.doctype == "Purchase Order":
		return flt(item.get("base_net_amount")) or flt(item.get("amount"))
	return flt(item.get("amount")) or flt(item.get("qty")) * flt(item.get("rate"))


def _fill_heads_and_rates(doc):
	"""Default budget_head from the BOQ line, and an estimated rate on MR lines without one."""
	for item in doc.get("items", []):
		if not item.get("budget_head") and item.get("against_boq_item"):
			item.budget_head = resolve_budget_head(item.against_boq_item, cost_type_for_item(item.item_code))
		if doc.doctype == "Material Request" and not flt(item.get("rate")) and item.get("item_code"):
			rate = 0
			if item.get("against_boq_item"):
				rate = flt(frappe.db.get_value("BOQ Item", item.against_boq_item, "rate"))
			if not rate:
				rate = flt(frappe.get_cached_value("Item", item.item_code, "last_purchase_rate")) or flt(
					frappe.get_cached_value("Item", item.item_code, "valuation_rate"))
			if rate:
				item.rate = rate
				item.amount = flt(item.qty) * rate


def default_budget_heads(doc, method=None):
	"""validate hook for Purchase Invoice / Purchase Receipt / Stock Entry: fill budget_head from the BOQ line."""
	for item in doc.get("items", []):
		if item.get("budget_head") or not item.get("against_boq_item"):
			continue
		item.budget_head = resolve_budget_head(item.against_boq_item, cost_type_for_item(item.get("item_code")))


def _group_doc_amounts(doc):
	groups = defaultdict(float)
	for item in doc.get("items", []):
		project = item.get("project") or doc.get("project")
		revision = item.get("project_revision") or doc.get("project_revision") or ""
		if project and item.get("budget_head"):
			groups[(project, revision, item.budget_head)] += _line_amount(doc, item)
	return groups


def evaluate_doc(doc):
	"""Projected utilisation per (project, scope, head) including this document. Does not mutate `doc`."""
	results = []
	include_requested = doc.doctype == "Material Request"
	for (project, revision, head), this_amount in _group_doc_amounts(doc).items():
		budget_name = get_active_budget(project, revision)
		if not budget_name:
			continue
		budget = frappe.db.get_value(
			"Project Budget", budget_name,
			["name", "company", "warn_threshold_percent", "stop_threshold_percent",
			 "action_on_overrun", "override_role"], as_dict=True,
		)
		target = frappe.db.get_value("Project Budget Line", {"parent": budget_name, "budget_head": head}, "target_amount")
		usage = get_usage(project, head, budget.company, exclude=doc.name, budget=budget_name, revision=revision)
		projected = usage["committed"] + usage["actual"] + this_amount
		if include_requested:
			projected += usage["requested"]
		target = flt(target)
		percent = (projected / target * 100.0) if target else 100.0
		results.append(frappe._dict({
			"project": project, "revision": revision,
			"scope_label": "{0} / {1}".format(project, revision) if revision else project,
			"budget_head": head, "budget": budget_name, "budgeted": target > 0,
			"target": target, "this_amount": this_amount, "projected": projected, "percent": percent,
			"status": status_for(percent, budget.warn_threshold_percent, budget.stop_threshold_percent),
			"action": budget.action_on_overrun, "override_role": budget.override_role,
			**usage,
		}))
	return results


def check_budget(doc, method=None):
	"""doc_events hook for Material Request / Purchase Order (validate + before_submit)."""
	if doc.doctype == "Material Request" and doc.material_request_type != "Purchase":
		return
	if frappe.flags.in_import or frappe.flags.in_migrate or doc.flags.ignore_budget_check:
		return

	_fill_heads_and_rates(doc)

	enforce = method == "before_submit"
	if method == "validate" and doc._action == "submit":
		return  # before_submit reports it; avoid double messages

	currency = frappe.get_cached_value("Company", doc.company, "default_currency")
	user_roles = set(frappe.get_roles())

	for r in evaluate_doc(doc):
		if r.status == "Within Budget":
			continue
		if not r.budgeted:
			msg = _("{0} is not budgeted for project {1} (Project Budget {2}). This document adds {3}.").format(
				frappe.bold(r.budget_head), r.scope_label, r.budget, fmt_money(r.this_amount, currency=currency))
		else:
			msg = _("{0} on project {1}: this document takes projected spend to {2} of {3} target ({4}%).").format(
				frappe.bold(r.budget_head), r.scope_label, fmt_money(r.projected, currency=currency),
				fmt_money(r.target, currency=currency), round(r.percent, 1))

		blocking = enforce and r.status == "Overrun" and r.action == "Stop"
		if blocking and not (r.override_role and r.override_role in user_roles):
			frappe.throw(msg + "<br>" + _("Submission is blocked by the Project Budget. A user with role {0} can override.").format(
				frappe.bold(r.override_role or "Budget Controller")), title=_("Budget Overrun"))
		frappe.msgprint(msg, title=_("Budget Overrun") if r.status == "Overrun" else _("Budget Warning"),
						indicator="red" if r.status == "Overrun" else "orange")


@frappe.whitelist()
def get_budget_preview(doc):
	"""Live form alert for unsaved MR/PO documents (called from public/js/budget_check.js)."""
	doc = frappe.get_doc(json.loads(doc) if isinstance(doc, str) else doc)
	if not frappe.has_permission(doc.doctype, "read"):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	if doc.doctype == "Material Request" and doc.material_request_type != "Purchase":
		return []
	_fill_heads_and_rates(doc)  # on the in-memory copy only
	return [
		{"budget_head": r.budget_head, "project": r.project, "percent": round(r.percent, 1),
		 "status": r.status, "budgeted": r.budgeted, "target": r.target, "projected": r.projected}
		for r in evaluate_doc(doc)
	]
