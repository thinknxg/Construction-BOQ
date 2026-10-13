import frappe
from frappe import _
from frappe.utils import date_diff, getdate, nowdate


def execute(filters=None):
	filters = frappe._dict(filters or {})
	conditions = {}
	for key in ("project", "document_type", "discipline", "status"):
		if filters.get(key):
			conditions[key] = filters.get(key)

	docs = frappe.get_all("Engineering Document", filters=conditions, fields=[
		"name", "document_number", "title", "document_type", "discipline", "project", "current_revision",
		"status", "approved_on", "issued_on", "response_due_date", "rfi_response", "ncr_severity", "modified",
	], order_by="document_type, name")

	rev_counts = {}
	if docs:
		rev_counts = dict(frappe.db.sql("""select parent, count(*) from `tabEngineering Document Revision`
			where parenttype='Engineering Document' and parent in %s group by parent""", (tuple(d.name for d in docs),)))

	today = getdate(nowdate())
	data = []
	for d in docs:
		overdue = 0
		if d.document_type == "RFI" and d.response_due_date and not (d.rfi_response or "").strip():
			overdue = max(date_diff(today, d.response_due_date), 0)
		if filters.only_open and d.status == "Issued":
			continue
		data.append({**d, "revisions": rev_counts.get(d.name, 1), "days_overdue": overdue})

	columns = [
		{"label": _("Document"), "fieldname": "name", "fieldtype": "Link", "options": "Engineering Document", "width": 150},
		{"label": _("Title"), "fieldname": "title", "fieldtype": "Data", "width": 200},
		{"label": _("Type"), "fieldname": "document_type", "fieldtype": "Data", "width": 100},
		{"label": _("Discipline"), "fieldname": "discipline", "fieldtype": "Data", "width": 100},
		{"label": _("Project"), "fieldname": "project", "fieldtype": "Link", "options": "Project", "width": 120},
		{"label": _("Rev"), "fieldname": "current_revision", "fieldtype": "Data", "width": 55},
		{"label": _("Revisions"), "fieldname": "revisions", "fieldtype": "Int", "width": 80},
		{"label": _("Status"), "fieldname": "status", "fieldtype": "Data", "width": 110},
		{"label": _("Approved On"), "fieldname": "approved_on", "fieldtype": "Datetime", "width": 140},
		{"label": _("Issued On"), "fieldname": "issued_on", "fieldtype": "Datetime", "width": 140},
		{"label": _("RFI Due"), "fieldname": "response_due_date", "fieldtype": "Date", "width": 95},
		{"label": _("Days Overdue"), "fieldname": "days_overdue", "fieldtype": "Int", "width": 95},
		{"label": _("NCR Severity"), "fieldname": "ncr_severity", "fieldtype": "Data", "width": 95},
	]

	summary = []
	for status, color in (("Draft", "Grey"), ("Under Review", "Orange"), ("Approved", "Blue"), ("Issued", "Green")):
		summary.append({"label": _(status), "value": sum(1 for d in data if d["status"] == status),
						"datatype": "Int", "indicator": color})
	summary.append({"label": _("Overdue RFIs"), "value": sum(1 for d in data if d["days_overdue"] > 0),
					"datatype": "Int", "indicator": "Red"})
	return columns, data, None, None, summary
