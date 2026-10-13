import frappe
from frappe import _
from frappe.model.document import Document


class ProjectRevision(Document):
    def validate(self):
        if frappe.db.get_value("Project", self.project, "name") is None:
            frappe.throw(_("Project {0} does not exist").format(self.project))
        before = self.get_doc_before_save()
        if before and before.project != self.project and self.has_records():
            frappe.throw(_("The main project cannot be changed once records are booked to this revision"))

    def on_submit(self):
        self.db_set("status", "Approved")

    def before_cancel(self):
        if self.has_records():
            frappe.throw(_("{0} already has records (BOQ, budget or accounting entries) and cannot be cancelled").format(self.name))

    def on_cancel(self):
        self.db_set("status", "Closed")

    def has_records(self):
        for dt in ("BOQ", "Project Budget", "GL Entry"):
            if frappe.db.has_column(dt, "project_revision") and frappe.db.exists(dt, {"project_revision": self.name}):
                return True
        return False

    def on_trash(self):
        if self.has_records():
            frappe.throw(_("{0} already has records (BOQ, budget or accounting entries) and cannot be deleted").format(self.name))
