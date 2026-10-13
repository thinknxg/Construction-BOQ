import frappe
from frappe import _
from frappe.utils import flt


def execute(filters=None):
    filters = frappe._dict(filters or {})
    if not frappe.db.has_column("GL Entry", "budget_head"):
        frappe.throw(_("GL Entry has no Budget Head field. Create the Budget Head Accounting Dimension first."))
    heads = frappe.get_all("Budget Head", pluck="name", order_by="name")
    columns, keys = get_columns(heads)
    return columns, get_data(filters, keys)


def get_columns(heads):
    cols = [{"label": _("Account"), "fieldname": "account", "fieldtype": "Data", "width": 280}]
    keys = {}
    for i, head in enumerate(heads):
        keys[head] = f"h_{i}"
        cols.append({"label": head, "fieldname": f"h_{i}", "fieldtype": "Currency", "width": 130})
    keys[""] = "untagged"
    cols.append({"label": _("Untagged"), "fieldname": "untagged", "fieldtype": "Currency", "width": 130})
    cols.append({"label": _("Total"), "fieldname": "total", "fieldtype": "Currency", "width": 130})
    return cols, keys


def get_data(filters, keys):
    conds = ["gl.is_cancelled = 0", "a.root_type in ('Income', 'Expense')"]
    values = {}
    for fname, cond in (
        ("company", "gl.company = %(company)s"),
        ("project", "gl.project = %(project)s"),
        ("from_date", "gl.posting_date >= %(from_date)s"),
        ("to_date", "gl.posting_date <= %(to_date)s"),
    ):
        if filters.get(fname):
            conds.append(cond)
            values[fname] = filters.get(fname)

    rows = frappe.db.sql(
        """
        select gl.account, a.root_type, ifnull(gl.budget_head, '') as head,
               sum(gl.credit - gl.debit) as net
        from `tabGL Entry` gl join `tabAccount` a on a.name = gl.account
        where {conds}
        group by gl.account, a.root_type, ifnull(gl.budget_head, '')
        order by a.root_type, gl.account
        """.format(conds=" and ".join(conds)),
        values,
        as_dict=True,
    )

    value_keys = list(keys.values())
    sections = {"Income": {}, "Expense": {}}
    for r in rows:
        sign = 1 if r.root_type == "Income" else -1
        acc = sections[r.root_type].setdefault(r.account, {})
        key = keys.get(r.head, "untagged")
        acc[key] = acc.get(key, 0) + sign * flt(r.net)

    def make_row(label, vals, indent=0):
        row = {"account": label, "indent": indent}
        for k in value_keys:
            row[k] = flt(vals.get(k))
        row["total"] = sum(flt(vals.get(k)) for k in value_keys)
        return row

    data = []
    totals = {}
    for root, title in (("Income", _("Income")), ("Expense", _("Expense"))):
        data.append({"account": title, "indent": 0})
        sec_total = {}
        for account, vals in sections[root].items():
            data.append(make_row(account, vals, 1))
            for k in value_keys:
                sec_total[k] = sec_total.get(k, 0) + flt(vals.get(k))
        data.append(make_row(_("Total {0}").format(title), sec_total))
        data.append({})
        totals[root] = sec_total

    profit = {k: flt(totals["Income"].get(k)) - flt(totals["Expense"].get(k)) for k in value_keys}
    data.append(make_row(_("Net Profit"), profit))
    return data
