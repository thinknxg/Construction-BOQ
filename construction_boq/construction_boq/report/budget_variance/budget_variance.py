import frappe
from frappe import _
from frappe.utils import flt

from construction_boq.utils.budget import get_unattributed, get_usage, status_for


def execute(filters=None):
    filters = frappe._dict(filters or {})
    conditions = {"docstatus": 1}
    if filters.project:
        conditions["project"] = filters.project
    if filters.company:
        conditions["company"] = filters.company

    has_scope = frappe.db.has_column("Project Budget", "project_revision")
    fields = ["name", "project", "company", "warn_threshold_percent", "stop_threshold_percent"]
    if has_scope:
        fields.append("project_revision")
    budgets = frappe.get_all("Project Budget", filters=conditions, fields=fields, order_by="project, creation")

    data, chart_labels, chart_target, chart_spent = [], [], [], []
    totals = frappe._dict(target=0, original=0, requested=0, committed=0, actual=0, unattributed=0)
    for b in budgets:
        scope = (b.get("project_revision") if has_scope else None) or _("Base")
        totals.unattributed += get_unattributed(b.project, b.company, b.name)
        lines = frappe.get_all("Project Budget Line", filters={"parent": b.name, "parenttype": "Project Budget"},
                               fields=["budget_head", "cost_type", "target_amount", "original_target"], order_by="idx")
        for line in lines:
            if filters.cost_type and line.cost_type != filters.cost_type:
                continue
            u = get_usage(b.project, line.budget_head, b.company, budget=b.name)
            target = flt(line.target_amount)
            spent = u["committed"] + u["actual"]
            pct = (spent / target * 100.0) if target else (100.0 if spent else 0)
            status = status_for(pct, b.warn_threshold_percent, b.stop_threshold_percent)
            if filters.only_flagged and status == "Within Budget":
                continue
            data.append({
                "project": b.project, "scope": scope, "project_budget": b.name, "budget_head": line.budget_head,
                "cost_type": line.cost_type, "original_target": flt(line.original_target) or target,
                "revision_change": target - (flt(line.original_target) or target), "target": target, "requested": u["requested"],
                "committed": u["committed"], "actual": u["actual"], "remaining": target - spent,
                "variance": target - spent, "utilised": pct, "status": status,
            })
            for k in ("requested", "committed", "actual"):
                totals[k] += u[k]
            totals.target += target
            totals.original += flt(line.original_target) or target
            label = "{0}: {1}".format(scope, line.budget_head) if filters.project else "{0} {1}: {2}".format(b.project, scope, line.budget_head)
            chart_labels.append(label)
            chart_target.append(target)
            chart_spent.append(spent)

    columns = [
        {"label": _("Project"), "fieldname": "project", "fieldtype": "Link", "options": "Project", "width": 140},
        {"label": _("Scope"), "fieldname": "scope", "fieldtype": "Data", "width": 120},
        {"label": _("Budget Head"), "fieldname": "budget_head", "fieldtype": "Link", "options": "Budget Head", "width": 150},
        {"label": _("Cost Type"), "fieldname": "cost_type", "fieldtype": "Data", "width": 100},
        {"label": _("Original Target"), "fieldname": "original_target", "fieldtype": "Currency", "width": 120},
        {"label": _("Revisions"), "fieldname": "revision_change", "fieldtype": "Currency", "width": 110},
        {"label": _("Current Target"), "fieldname": "target", "fieldtype": "Currency", "width": 120},
        {"label": _("Requested"), "fieldname": "requested", "fieldtype": "Currency", "width": 110},
        {"label": _("Committed"), "fieldname": "committed", "fieldtype": "Currency", "width": 120},
        {"label": _("Actual"), "fieldname": "actual", "fieldtype": "Currency", "width": 120},
        {"label": _("Remaining"), "fieldname": "remaining", "fieldtype": "Currency", "width": 120},
        {"label": _("Utilised %"), "fieldname": "utilised", "fieldtype": "Percent", "width": 95},
        {"label": _("Status"), "fieldname": "status", "fieldtype": "Data", "width": 110},
        {"label": _("Project Budget"), "fieldname": "project_budget", "fieldtype": "Link", "options": "Project Budget", "width": 130},
    ]

    chart = None
    if chart_labels:
        chart = {
            "data": {"labels": chart_labels, "datasets": [
                {"name": _("Target"), "values": chart_target},
                {"name": _("Committed + Actual"), "values": chart_spent},
            ]},
            "type": "bar", "colors": ["#7cd6fd", "#ff5858"],
        }

    spent = totals.committed + totals.actual
    summary = [
        {"label": _("Original Target"), "value": totals.original, "datatype": "Currency", "indicator": "Grey"},
        {"label": _("Current Target"), "value": totals.target, "datatype": "Currency", "indicator": "Blue"},
        {"label": _("Committed"), "value": totals.committed, "datatype": "Currency", "indicator": "Orange"},
        {"label": _("Actual"), "value": totals.actual, "datatype": "Currency", "indicator": "Orange"},
        {"label": _("Remaining"), "value": totals.target - spent, "datatype": "Currency",
         "indicator": "Green" if totals.target >= spent else "Red"},
    ]
    message = None
    if totals.unattributed:
        summary.append({"label": _("Unattributed (shared accounts)"), "value": totals.unattributed,
                        "datatype": "Currency", "indicator": "Red"})
        message = _("Some spend sits on accounts shared between budget heads without a Budget Head on the transaction, "
                    "so it is not counted against any head. See the <a href='/app/query-report/Unattributed Project Costs'>"
                    "Unattributed Project Costs</a> report to fix it.")
    return columns, data, message, chart, summary
