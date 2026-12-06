import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

ROLES = (
	"BOQ Manager", "BOQ Estimator", "Site Engineer",
	"Budget Controller", "Tender Manager", "Document Controller", "Engineering Reviewer",
)

WORKFLOW_STATE_STYLES = {
	"Draft": "", "Submitted": "Primary", "Estimated": "Warning", "Approved": "Success",
	"Released": "Success", "In Progress": "Primary", "Completed": "Success", "Closed": "Inverse",
	"Open": "Primary", "Under Evaluation": "Warning", "Awarded": "Success", "Cancelled": "Danger",
	"Under Review": "Warning", "Issued": "Success", "Pending Approval": "Warning", "Rejected": "Danger",
}

PRINT_FORMAT_HTML = """<style>
.boq-print table { width: 100%; border-collapse: collapse; font-size: 11px; }
.boq-print th, .boq-print td { border: 1px solid #999; padding: 4px 6px; }
.boq-print .section-row { background: #eee; font-weight: bold; }
.boq-print .subtotal-row { font-weight: bold; background: #f5f5f5; }
</style>
<div class="boq-print">
  <h2>Bill of Quantities</h2>
  <table>
    <tr><td><b>BOQ No:</b> {{ doc.name }}</td><td><b>Project:</b> {{ doc.project or "" }}</td></tr>
    <tr><td><b>Customer:</b> {{ doc.customer or "" }}</td><td><b>Date:</b> {{ frappe.utils.formatdate(doc.boq_date) }}</td></tr>
  </table>
  <br>
  <table>
    <thead>
      <tr><th>#</th><th>Description</th><th>UOM</th><th>Qty</th><th>Rate</th><th>Amount</th></tr>
    </thead>
    <tbody>
      {% set ns = namespace(current_section=None, section_total=0, grand_total=0, idx=0) %}
      {% for item in doc.boq_items %}
        {% if item.work_section != ns.current_section %}
          {% if ns.current_section is not none %}
          <tr class="subtotal-row"><td colspan="5" style="text-align:right">Subtotal</td><td>{{ "%.2f"|format(ns.section_total) }}</td></tr>
          {% endif %}
          <tr class="section-row"><td colspan="6">{{ item.work_section or "General" }}</td></tr>
          {% set ns.current_section = item.work_section %}
          {% set ns.section_total = 0 %}
        {% endif %}
        {% set ns.idx = ns.idx + 1 %}
        <tr>
          <td>{{ ns.idx }}</td>
          <td>{{ item.description or item.item_code }}</td>
          <td>{{ item.uom or "" }}</td>
          <td>{{ item.quantity }}</td>
          <td>{{ "%.2f"|format(item.rate or 0) }}</td>
          <td>{{ "%.2f"|format(item.amount or 0) }}</td>
        </tr>
        {% set ns.section_total = ns.section_total + (item.amount or 0) %}
        {% set ns.grand_total = ns.grand_total + (item.amount or 0) %}
      {% endfor %}
      {% if ns.current_section is not none %}
      <tr class="subtotal-row"><td colspan="5" style="text-align:right">Subtotal</td><td>{{ "%.2f"|format(ns.section_total) }}</td></tr>
      {% endif %}
      <tr class="subtotal-row"><td colspan="5" style="text-align:right">Grand Total</td><td>{{ "%.2f"|format(ns.grand_total) }}</td></tr>
    </tbody>
  </table>
</div>
"""


SEED_PATCHES = ("estimate_quantity_rules", "product_designer_masters", "opening_type_attributes", "production_masters", "costing_portal_masters")


def seed_masters():
	"""A fresh install marks every entry in patches.txt as already run without running it, so the master data those
	patches seed (Opening Types, Material Types, Product Categories, fabrication Operations, QC checklist, e-mail
	templates, quantity rules) would be missing. All of them are idempotent: run them here too."""
	import importlib

	for name in SEED_PATCHES:
		importlib.import_module("construction_boq.patches." + name).execute()


def after_install():
	setup()
	seed_masters()


def after_migrate():
	# Idempotent: lets existing sites pick up new roles, fields and workflows via `bench migrate`
	setup()


def setup():
	create_roles()
	add_custom_fields()
	create_budget_head_dimension()
	create_boq_settings()
	create_workflow_masters()
	create_workflows()
	backfill_budget_originals()
	create_print_format()
	frappe.db.commit()


def create_roles():
	for role in ROLES:
		if not frappe.db.exists("Role", role):
			frappe.get_doc({"doctype": "Role", "role_name": role, "desk_access": 1}).insert(ignore_permissions=True)


def add_custom_fields():
	def boq_link_fields(with_budget_head):
		fields = [
			dict(fieldname="against_boq", label="Against BOQ", fieldtype="Link", options="BOQ",
				 insert_after="item_code", allow_on_submit=1, no_copy=1, print_hide=1),
			dict(fieldname="against_boq_item", label="Against BOQ Item", fieldtype="Data",
				 hidden=1, insert_after="against_boq", allow_on_submit=1, no_copy=1, print_hide=1),
		]
		if with_budget_head:
			fields.append(dict(fieldname="budget_head", label="Budget Head", fieldtype="Link",
							   options="Budget Head", insert_after="against_boq_item", print_hide=1,
							   description="Defaults from the BOQ line's work section"))
		return fields

	create_custom_fields({
		"Material Request Item": boq_link_fields(True),
		"Purchase Order Item": boq_link_fields(True),
		"Purchase Receipt Item": boq_link_fields(True),
		"Purchase Invoice Item": boq_link_fields(True),
		"Stock Entry Detail": boq_link_fields(True),
		"Item": [
			dict(fieldname="boq_profile_section", label="Profile", fieldtype="Section Break", insert_after="brand", collapsible=0),
			dict(fieldname="profile", label="Profile", fieldtype="Link", options="Profile", insert_after="boq_profile_section",
				 in_standard_filter=1, search_index=1, print_hide=1,
				 description="Aluminium / uPVC / steel profile this item is (or is made from). Many items can share one Profile."),
		],
		"Purchase Order": [
			dict(fieldname="tender", label="Tender", fieldtype="Link", options="Tender",
				 insert_after="supplier", read_only=1, no_copy=1, print_hide=1),
		],
	}, update=True)


def create_budget_head_dimension():
	"""
	Register Budget Head as an thinkNXG ERP Accounting Dimension. thinkNXG ERP then adds budget_head to GL Entry,
	Journal Entry Account and the other accounting doctypes, and copies it from transaction lines into
	the GL. That lets several budget heads share one GL account (e.g. Cost of Goods Sold) without
	double-counting. Item tables where this app already created budget_head keep that field.
	"""
	if not frappe.db.exists("DocType", "Accounting Dimension"):
		return
	name = frappe.db.get_value("Accounting Dimension", {"document_type": "Budget Head"}, "name")
	if not name:
		dim = frappe.get_doc({"doctype": "Accounting Dimension", "document_type": "Budget Head", "label": "Budget Head"})
		dim.insert(ignore_permissions=True)
		name = dim.name
	try:
		# Normally queued as a background job; run it now so the GL column exists right after install
		from erpnext.accounts.doctype.accounting_dimension.accounting_dimension import make_dimension_in_accounting_doctypes
		make_dimension_in_accounting_doctypes(frappe.get_doc("Accounting Dimension", name))
	except Exception:
		frappe.log_error(title="construction_boq: Budget Head dimension fields will be added by the queued job")


def create_boq_settings():
	doc = frappe.get_single("BOQ Settings")
	if not doc.get("default_overhead_percent"):
		doc.default_overhead_percent = 10
		doc.default_margin_percent = 12
		doc.default_retention_percent = 5
		doc.auto_create_material_request = 1
		doc.save(ignore_permissions=True)


def create_workflow_masters():
	"""Workflow Document State / Transition rows link to these masters, so they must exist first."""
	for state, style in WORKFLOW_STATE_STYLES.items():
		if not frappe.db.exists("Workflow State", state):
			frappe.get_doc({"doctype": "Workflow State", "workflow_state_name": state, "style": style}).insert(
				ignore_permissions=True)
	actions = {t[1] for wf in WORKFLOWS.values() for t in wf["transitions"]}
	for action in actions:
		if not frappe.db.exists("Workflow Action Master", action):
			frappe.get_doc({"doctype": "Workflow Action Master", "workflow_action_name": action}).insert(
				ignore_permissions=True)


# name -> spec. states: (state, doc_status, allow_edit role); transitions: (from, action, to, role[, allow_self_approval])
WORKFLOWS = {
	"BOQ Approval Workflow": {
		"document_type": "BOQ",
		"states": [
			("Draft", "0", "BOQ Estimator"), ("Submitted", "1", "BOQ Estimator"),
			("Estimated", "1", "BOQ Estimator"), ("Approved", "1", "BOQ Manager"),
			("Released", "1", "BOQ Manager"), ("In Progress", "1", "Site Engineer"),
			("Completed", "1", "Site Engineer"), ("Closed", "1", "BOQ Manager"),
			("Cancelled", "2", "BOQ Manager"),
		],
		"transitions": [
			("Draft", "Submit", "Submitted", "BOQ Estimator"),
			("Submitted", "Estimate", "Estimated", "BOQ Estimator"),
			("Estimated", "Approve", "Approved", "BOQ Manager"),
			("Approved", "Release", "Released", "BOQ Manager"),
			("Released", "Start Progress", "In Progress", "Site Engineer"),
			("In Progress", "Complete", "Completed", "Site Engineer"),
			("Completed", "Close", "Closed", "BOQ Manager"),
			("Submitted", "Cancel", "Cancelled", "BOQ Manager"),
			("Estimated", "Cancel", "Cancelled", "BOQ Manager"),
			("Approved", "Cancel", "Cancelled", "BOQ Manager"),
			("Released", "Cancel", "Cancelled", "BOQ Manager"),
		],
	},
	"Tender Lifecycle": {
		"document_type": "Tender",
		"states": [
			("Draft", "0", "Tender Manager"), ("Open", "0", "Tender Manager"),
			("Under Evaluation", "0", "Tender Manager"), ("Awarded", "0", "Tender Manager"),
			("Cancelled", "0", "Tender Manager"),
		],
		"transitions": [
			("Draft", "Publish", "Open", "Tender Manager"),
			("Open", "Close Bidding", "Under Evaluation", "Tender Manager"),
			("Under Evaluation", "Reopen Bidding", "Open", "Tender Manager"),
			("Under Evaluation", "Award", "Awarded", "Tender Manager"),
			("Draft", "Cancel Tender", "Cancelled", "Tender Manager"),
			("Open", "Cancel Tender", "Cancelled", "Tender Manager"),
			("Under Evaluation", "Cancel Tender", "Cancelled", "Tender Manager"),
		],
	},
	"Project Budget Revision Approval": {
		"document_type": "Project Budget Revision",
		"states": [
			("Draft", "0", "BOQ Manager"), ("Pending Approval", "0", "Budget Controller"),
			("Rejected", "0", "BOQ Manager"), ("Approved", "1", "Budget Controller"),
			("Cancelled", "2", "Budget Controller"),
		],
		"transitions": [
			("Draft", "Submit for Approval", "Pending Approval", "BOQ Manager"),
			("Draft", "Submit for Approval", "Pending Approval", "Budget Controller"),
			("Pending Approval", "Approve", "Approved", "Budget Controller", 0),
			("Pending Approval", "Reject", "Rejected", "Budget Controller"),
			("Rejected", "Rework", "Draft", "BOQ Manager"),
			("Rejected", "Rework", "Draft", "Budget Controller"),
			("Approved", "Cancel", "Cancelled", "Budget Controller"),
		],
	},
	"Engineering Document Review": {
		"document_type": "Engineering Document",
		"states": [
			("Draft", "0", "Document Controller"), ("Under Review", "0", "Engineering Reviewer"),
			("Approved", "0", "Document Controller"), ("Issued", "0", "Document Controller"),
		],
		"transitions": [
			("Draft", "Submit for Review", "Under Review", "Document Controller"),
			("Draft", "Submit for Review", "Under Review", "Site Engineer"),
			("Under Review", "Approve", "Approved", "Engineering Reviewer", 0),
			("Under Review", "Reject", "Draft", "Engineering Reviewer"),
			("Approved", "Issue", "Issued", "Document Controller"),
		],
	},
}


def _state_rows(spec):
	return [{"state": st, "doc_status": d, "allow_edit": r} for st, d, r in spec["states"]]


def _transition_rows(spec):
	return [
		{"state": t[0], "action": t[1], "next_state": t[2], "allowed": t[3],
		 "allow_self_approval": t[4] if len(t) > 4 else 1}
		for t in spec["transitions"]
	]


def create_workflows():
	"""Create missing workflows; on existing ones, add any missing states/transitions (never removes)."""
	for name, spec in WORKFLOWS.items():
		if frappe.db.exists("Workflow", name):
			wf = frappe.get_doc("Workflow", name)
			have_states = {row.state for row in wf.states}
			have_trans = {(t.state, t.action, t.next_state, t.allowed) for t in wf.transitions}
			changed = False
			for row in _state_rows(spec):
				if row["state"] not in have_states:
					wf.append("states", row)
					changed = True
			for row in _transition_rows(spec):
				if (row["state"], row["action"], row["next_state"], row["allowed"]) not in have_trans:
					wf.append("transitions", row)
					changed = True
			if changed:
				wf.save(ignore_permissions=True)
			continue

		# only one active workflow per doctype
		frappe.db.set_value("Workflow", {"document_type": spec["document_type"], "is_active": 1}, "is_active", 0)
		frappe.get_doc({
			"doctype": "Workflow",
			"workflow_name": name,
			"document_type": spec["document_type"],
			"workflow_state_field": "status",
			"is_active": 1,
			"override_status": 1,
			"send_email_alert": 0,
			"states": _state_rows(spec),
			"transitions": _transition_rows(spec),
		}).insert(ignore_permissions=True)


def backfill_budget_originals():
	"""Budgets submitted before revisions existed: their current target is the original."""
	frappe.db.sql("""update `tabProject Budget Line` l
		inner join `tabProject Budget` b on b.name = l.parent
		set l.original_target = l.target_amount
		where b.docstatus = 1 and ifnull(l.original_target, 0) = 0 and ifnull(l.revised_change, 0) = 0""")
	frappe.db.sql("""update `tabProject Budget` set original_total_target = total_target
		where docstatus = 1 and ifnull(original_total_target, 0) = 0 and ifnull(revision_no, 0) = 0""")


def create_print_format():
	if frappe.db.exists("Print Format", "BOQ Standard"):
		return
	frappe.get_doc({
		"doctype": "Print Format",
		"name": "BOQ Standard",
		"doc_type": "BOQ",
		"module": "Construction BOQ",
		"custom_format": 1,
		"print_format_type": "Jinja",
		"html": PRINT_FORMAT_HTML,
		"standard": "No",
	}).insert(ignore_permissions=True)
