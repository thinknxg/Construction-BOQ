import frappe
from frappe import _

from erpnext.accounts.report.profit_and_loss_statement.profit_and_loss_statement import execute as profit_and_loss


def get_project_family(main_project):
    """The main project plus every sub project (project revision) created under it."""
    subs = frappe.get_all("Project", filters={"parent_project": main_project}, pluck="name", order_by="creation asc")
    return [main_project] + subs


def execute(filters=None):
    filters = frappe._dict(filters or {})
    main = filters.get("main_project")
    if not main:
        frappe.throw(_("Please select a Main Project"))

    # Run the standard Profit and Loss Statement for the main project and all its sub projects together
    filters.project = get_project_family(main)
    return profit_and_loss(filters)
