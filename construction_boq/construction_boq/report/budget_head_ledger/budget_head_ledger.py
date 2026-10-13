import frappe
from frappe import _


def execute(filters=None):
    filters = frappe._dict(filters or {})
    if not frappe.db.has_column("GL Entry", "budget_head"):
        frappe.throw(_("GL Entry has no Budget Head field. Create the Budget Head Accounting Dimension first."))
    columns = [
        {"label": _("Posting Date"), "fieldname": "posting_date", "fieldtype": "Date", "width": 100},
        {"label": _("Voucher Type"), "fieldname": "voucher_type", "fieldtype": "Data", "width": 130},
        {"label": _("Voucher No"), "fieldname": "voucher_no", "fieldtype": "Dynamic Link", "options": "voucher_type", "width": 170},
        {"label": _("Account"), "fieldname": "account", "fieldtype": "Link", "options": "Account", "width": 200},
        {"label": _("Budget Head"), "fieldname": "budget_head", "fieldtype": "Link", "options": "Budget Head", "width": 130},
        {"label": _("Project"), "fieldname": "project", "fieldtype": "Link", "options": "Project", "width": 110},
        {"label": _("Cost Center"), "fieldname": "cost_center", "fieldtype": "Link", "options": "Cost Center", "width": 140},
        {"label": _("Debit"), "fieldname": "debit", "fieldtype": "Currency", "width": 110},
        {"label": _("Credit"), "fieldname": "credit", "fieldtype": "Currency", "width": 110},
    ]
    conds = ["is_cancelled = 0"]
    values = {}
    for fname, cond in (
        ("company", "company = %(company)s"),
        ("project", "project = %(project)s"),
        ("account", "account = %(account)s"),
        ("budget_head", "budget_head = %(budget_head)s"),
        ("voucher_no", "voucher_no = %(voucher_no)s"),
        ("from_date", "posting_date >= %(from_date)s"),
        ("to_date", "posting_date <= %(to_date)s"),
    ):
        if filters.get(fname):
            conds.append(cond)
            values[fname] = filters.get(fname)
    if filters.get("tagged_only"):
        conds.append("ifnull(budget_head, '') != ''")
    data = frappe.db.sql(
        """
        select posting_date, voucher_type, voucher_no, account, budget_head, project,
               cost_center, debit, credit
        from `tabGL Entry`
        where {conds}
        order by posting_date, creation
        """.format(conds=" and ".join(conds)),
        values,
        as_dict=True,
    )
    return columns, data
