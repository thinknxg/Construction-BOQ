import frappe
from frappe import _

FIELDS = ["name", "total_target", "total_requested", "total_committed", "total_actual", "total_remaining", "utilised_percent"]


def execute(filters=None):
    filters = frappe._dict(filters or {})
    columns = [
        {"label": _("Scope"), "fieldname": "scope", "fieldtype": "Data", "width": 200},
        {"label": _("Budget"), "fieldname": "budget", "fieldtype": "Link", "options": "Project Budget", "width": 150},
        {"label": _("Target"), "fieldname": "target", "fieldtype": "Currency", "width": 120},
        {"label": _("Requested"), "fieldname": "requested", "fieldtype": "Currency", "width": 120},
        {"label": _("Committed"), "fieldname": "committed", "fieldtype": "Currency", "width": 120},
        {"label": _("Actual"), "fieldname": "actual", "fieldtype": "Currency", "width": 120},
        {"label": _("Remaining"), "fieldname": "remaining", "fieldtype": "Currency", "width": 120},
        {"label": _("Utilised %"), "fieldname": "utilised", "fieldtype": "Percent", "width": 100},
    ]
    if not filters.project:
        return columns, []

    scopes = [("", _("Base scope (main project)"))]
    for r in frappe.get_all("Project Revision", filters={"project": filters.project}, fields=["name", "status"], order_by="creation"):
        scopes.append((r.name, "{0} ({1})".format(r.name, r.status)))

    data, tot = [], dict(target=0, requested=0, committed=0, actual=0, remaining=0)
    for revision, label in scopes:
        flt = {"project": filters.project, "docstatus": 1,
               "project_revision": revision if revision else ["is", "not set"]}
        b = frappe.get_all("Project Budget", filters=flt, fields=FIELDS, order_by="creation desc", limit=1)
        b = b[0] if b else frappe._dict()
        row = {"scope": label, "budget": b.get("name"), "target": b.get("total_target") or 0,
               "requested": b.get("total_requested") or 0, "committed": b.get("total_committed") or 0,
               "actual": b.get("total_actual") or 0, "remaining": b.get("total_remaining") or 0,
               "utilised": b.get("utilised_percent") or 0}
        for k in tot:
            tot[k] += row[k]
        data.append(row)

    data.append({"scope": _("Project total"), "budget": None, **tot,
                 "utilised": (tot["actual"] / tot["target"] * 100) if tot["target"] else 0})
    return columns, data
