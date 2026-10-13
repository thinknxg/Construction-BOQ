import frappe
from frappe import _

from construction_boq.utils.budget import (
    get_budget_heads, get_budget_revision, get_head_accounts, get_shared_accounts, has_budget_head_dimension,
)


def execute(filters=None):
    filters = frappe._dict(filters or {})
    columns = [
        {"label": _("Posting Date"), "fieldname": "posting_date", "fieldtype": "Date", "width": 100},
        {"label": _("Voucher Type"), "fieldname": "voucher_type", "fieldtype": "Data", "width": 130},
        {"label": _("Voucher No"), "fieldname": "voucher_no", "fieldtype": "Dynamic Link", "options": "voucher_type", "width": 160},
        {"label": _("Account"), "fieldname": "account", "fieldtype": "Link", "options": "Account", "width": 180},
        {"label": _("Amount"), "fieldname": "amount", "fieldtype": "Currency", "width": 120},
        {"label": _("Candidate Heads"), "fieldname": "candidate_heads", "fieldtype": "Data", "width": 220},
        {"label": _("Project"), "fieldname": "project", "fieldtype": "Link", "options": "Project", "width": 120},
        {"label": _("Scope"), "fieldname": "scope", "fieldtype": "Data", "width": 120},
        {"label": _("Remarks"), "fieldname": "remarks", "fieldtype": "Data", "width": 200},
    ]

    budget_filters = {"docstatus": 1}
    if filters.project:
        budget_filters["project"] = filters.project
    if filters.company:
        budget_filters["company"] = filters.company
    budgets = frappe.get_all("Project Budget", filters=budget_filters, fields=["name", "project", "company"])

    untagged = "ifnull(budget_head, '')=''" if has_budget_head_dimension() else "1=1"
    has_scope = frappe.db.has_column("GL Entry", "project_revision")
    data = []
    for b in budgets:
        heads = get_budget_heads(b.name)
        shared = get_shared_accounts(heads, b.company)
        if not shared:
            continue
        revision = get_budget_revision(b.name) or ""
        owners = {a: ", ".join(h for h in heads if a in get_head_accounts(h, b.company)) for a in shared}
        scope_sql = " and ifnull(project_revision, '') = %s" if has_scope else ""
        args = [b.project, b.company, tuple(shared)] + ([revision] if has_scope else [])
        rows = frappe.db.sql("""select posting_date, voucher_type, voucher_no, account, project,
                sum(debit - credit) as amount, max(remarks) as remarks
            from `tabGL Entry`
            where project=%s and company=%s and is_cancelled=0 and {untagged} and account in %s{scope_sql}
            group by posting_date, voucher_type, voucher_no, account, project
            having abs(sum(debit - credit)) > 0.005
            order by posting_date, voucher_no""".format(untagged=untagged, scope_sql=scope_sql), args, as_dict=True)
        for r in rows:
            r["candidate_heads"] = owners.get(r.account)
            r["scope"] = revision or _("Base")
            data.append(r)
    return columns, data
