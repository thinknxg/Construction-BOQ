import frappe
from frappe import _
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

# Documents that post income or expense: they need an Approved (or later) Project Revision
POSTING_DOCTYPES = {
    "Material Request", "Purchase Order", "Purchase Receipt", "Purchase Invoice", "Stock Entry",
    "Sales Order", "Sales Invoice", "Delivery Note", "Journal Entry", "Payment Entry",
    "Timesheet", "Expense Claim",
}
# Planning documents: they only need the revision to belong to the same project
SCOPE_DOCTYPES = {"BOQ", "Project Budget", "RA Bill", "Measurement Sheet", "Tender"}
OPEN_STATUSES = ("Approved", "In Progress", "Completed")


def setup():
    """Runs after every bench migrate: custom fields on the planning documents and the accounting dimension."""
    ensure_fields()
    try:
        ensure_dimension()
    except Exception:
        frappe.log_error(title="Project Revision accounting dimension")


def ensure_fields():
    plain = {
        "fieldname": "project_revision", "label": "Project Revision", "fieldtype": "Link",
        "options": "Project Revision", "insert_after": "project",
        "description": "Leave empty for the main project's own scope",
    }
    fetched = dict(plain, fetch_from="boq.project_revision", read_only=1, insert_after="boq", description="")
    create_custom_fields({
        "BOQ": [plain],
        "Project Budget": [plain],
        "RA Bill": [fetched],
        "Measurement Sheet": [fetched],
    }, update=True)


def ensure_dimension():
    """Register Project Revision as an thinkNXG ERP Accounting Dimension so every transaction line and GL entry can carry it."""
    name = frappe.db.get_value("Accounting Dimension", {"document_type": "Project Revision"})
    if not name:
        name = frappe.get_doc({"doctype": "Accounting Dimension", "document_type": "Project Revision",
                               "label": "Project Revision"}).insert(ignore_permissions=True).name
    # thinkNXG ERP adds the dimension column to every accounting doctype in a queued job. Without a running worker the
    # Budget table keeps no project_revision column and every GL posting fails in the budget check, so run it now (idempotent).
    if not frappe.get_meta("Budget").has_field("project_revision"):
        from erpnext.accounts.doctype.accounting_dimension.accounting_dimension import make_dimension_in_accounting_doctypes
        make_dimension_in_accounting_doctypes(frappe.get_doc("Accounting Dimension", name))


def apply_project_revision(doc, method=None):
    """Keep every revision transaction on the main project.

    - a revision on the document header is copied down to the lines
    - a line tagged with a revision gets that revision's main project (a different project is refused)
    - postings are only allowed once the revision is Approved (a Closed revision still takes Journal Entries)
    """
    if doc.doctype not in POSTING_DOCTYPES and doc.doctype not in SCOPE_DOCTYPES:
        return
    if not doc.meta.has_field("project_revision"):
        return
    posting = doc.doctype in POSTING_DOCTYPES
    cache = {}

    def main_project_of(revision, current_project, where):
        if revision not in cache:
            cache[revision] = frappe.db.get_value("Project Revision", revision, ["project", "status"], as_dict=True)
        rev = cache[revision]
        if not rev:
            frappe.throw(_("{0}: Project Revision {1} does not exist").format(where, revision))
        if current_project and current_project != rev.project:
            frappe.throw(_("{0}: Project Revision {1} belongs to project {2}, not {3}").format(
                where, revision, rev.project, current_project))
        if posting and rev.status not in OPEN_STATUSES and not (rev.status == "Closed" and doc.doctype == "Journal Entry"):
            frappe.throw(_("{0}: Project Revision {1} is {2}. Submit it before posting to it").format(
                where, revision, rev.status))
        return rev.project

    header = doc.get("project_revision")
    if header and doc.meta.has_field("project"):
        doc.project = main_project_of(header, doc.get("project"), _(doc.doctype))
    elif header:
        main_project_of(header, None, _(doc.doctype))

    for table in doc.meta.get_table_fields():
        for row in doc.get(table.fieldname) or []:
            if not row.meta.has_field("project_revision"):
                continue
            if header and not row.get("project_revision"):
                row.project_revision = header
            revision = row.get("project_revision")
            if not revision:
                continue
            where = _("{0} row {1}").format(_(doc.doctype), row.idx)
            project = main_project_of(revision, row.get("project") if row.meta.has_field("project") else None, where)
            if row.meta.has_field("project"):
                row.project = project
