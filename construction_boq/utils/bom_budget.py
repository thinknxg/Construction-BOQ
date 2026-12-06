from collections import defaultdict

import frappe
from frappe import _
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.utils import flt

from construction_boq.utils.item_budget_head import get_item_budget_head


def setup():
    """Runs after migrate: fields that let a Project Budget be built from a BOM instead of a BOQ."""
    todo = {"BOM": [
        {"fieldname": "bom_project", "label": "Project", "fieldtype": "Link", "options": "Project", "insert_after": "company"},
        {"fieldname": "project_revision", "label": "Project Revision", "fieldtype": "Link", "options": "Project Revision",
         "insert_after": "bom_project", "description": "Leave empty for the main project's own scope"},
    ]}
    if not frappe.get_meta("BOM Item").has_field("budget_head"):
        todo["BOM Item"] = [{"fieldname": "budget_head", "label": "Budget Head", "fieldtype": "Link",
                             "options": "Budget Head", "insert_after": "amount"}]
    if not frappe.get_meta("Project Budget").has_field("bom"):
        todo["Project Budget"] = [{"fieldname": "bom", "label": "BOM", "fieldtype": "Link", "options": "BOM",
                                   "insert_after": "boq", "description": "Use a BOM instead of a BOQ as the budget source"}]
    create_custom_fields(todo, update=True)

    # thinkNXG ERP's own Project field is on the More Info tab: hide it, the Project field on the first tab replaces it
    frappe.make_property_setter({"doctype": "BOM", "fieldname": "project", "property": "hidden",
                                 "value": 1, "property_type": "Check"}, validate_fields_for_doctype=False)

    # the BOQ link stays mandatory for BOQ budgets, but not when a BOM is chosen
    f = frappe.get_meta("Project Budget", cached=False).get_field("boq")
    if f and f.reqd:
        frappe.make_property_setter({"doctype": "Project Budget", "fieldname": "boq", "property": "reqd",
                                     "value": 0, "property_type": "Check"}, validate_fields_for_doctype=False)
        frappe.make_property_setter({"doctype": "Project Budget", "fieldname": "boq", "property": "mandatory_depends_on",
                                     "value": "eval:!doc.bom", "property_type": "Code"}, validate_fields_for_doctype=False)


def validate_bom(doc, method=None):
    """Keep the visible Project and thinkNXG ERP's Project in step; a revision's BOM stays on the main project."""
    if doc.get("bom_project"):
        doc.project = doc.bom_project
    elif doc.get("project"):
        doc.bom_project = doc.project
    rev = doc.get("project_revision")
    if rev:
        main = frappe.db.get_value("Project Revision", rev, "project")
        if not main:
            frappe.throw(_("Project Revision {0} does not exist").format(rev))
        if doc.get("bom_project") and doc.bom_project != main:
            frappe.throw(_("Project Revision {0} belongs to project {1}, not {2}").format(rev, main, doc.bom_project))
        doc.bom_project = doc.project = main
    if not frappe.get_meta("BOM Item").has_field("budget_head"):
        return
    for row in doc.get("items") or []:
        if row.item_code and not row.get("budget_head"):
            head = get_item_budget_head(row.item_code, doc.get("company"))
            if head:
                row.budget_head = head


def validate_budget_source(doc, method=None):
    """A Project Budget comes from a BOQ or from a BOM, not both, and the BOM must be in the same scope."""
    if not doc.get("bom"):
        return
    if doc.get("boq"):
        frappe.throw(_("Use either a BOQ or a BOM for the budget, not both"))
    b = frappe.db.get_value("BOM", doc.bom, ["project", "project_revision", "docstatus"], as_dict=True)
    if not b or b.docstatus == 2:
        frappe.throw(_("BOM {0} is cancelled or does not exist").format(doc.bom))
    if b.project and doc.get("project") and b.project != doc.project:
        frappe.throw(_("BOM {0} belongs to project {1}").format(doc.bom, b.project))
    if (b.project_revision or "") != (doc.get("project_revision") or ""):
        frappe.throw(_("BOM {0} belongs to a different scope (Project Revision) than this budget").format(doc.bom))


@frappe.whitelist()
def allocate_from_bom(bom, project=None, project_revision=None):
    """Budget lines from a BOM's components: each row's Amount on its Budget Head."""
    b = frappe.get_doc("BOM", bom)
    if b.docstatus == 2:
        frappe.throw(_("BOM {0} is cancelled").format(bom))
    if b.get("project") and project and b.project != project:
        frappe.throw(_("BOM {0} belongs to project {1}").format(bom, b.project))
    if (b.get("project_revision") or "") != (project_revision or ""):
        frappe.throw(_("BOM {0} belongs to a different scope (Project Revision) than this budget").format(bom))

    totals = defaultdict(float)
    unallocated = 0.0
    has_head = frappe.get_meta("BOM Item").has_field("budget_head")
    for row in b.items:
        amount = flt(row.base_amount) or flt(row.amount)
        head = (row.get("budget_head") if has_head else None) or get_item_budget_head(row.item_code, b.company)
        if head:
            totals[head] += amount
        else:
            unallocated += amount
    return {"lines": [{"budget_head": h, "target_amount": a} for h, a in sorted(totals.items())],
            "unallocated": unallocated}
