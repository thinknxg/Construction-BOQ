from . import __version__ as app_version

app_name = "construction_boq"
app_title = "Construction BOQ"
app_publisher = "Kreatao"
app_description = "BOQ, budgeting, tendering and engineering document control for construction on Frappe/ERPNext v16"
app_email = "info@kreatao.com"
app_license = "MIT"
required_apps = ["frappe", "erpnext"]

LINKAGE = "construction_boq.utils.boq_linkage"
BUDGET_CHECK = "construction_boq.utils.budget.check_budget"

# Document Events
# ---------------
doc_events = {
	"BOQ": {"validate": "construction_boq.utils.sub_project.validate_boq_projects"},
	"Project": {"validate": "construction_boq.utils.sub_project.validate_parent", "autoname": "construction_boq.utils.sub_project.autoname", "on_update": "construction_boq.utils.sub_project.sync_main_project", "after_delete": "construction_boq.utils.sub_project.sync_main_project"},
	"*": {"before_validate": "construction_boq.utils.item_budget_head.default_budget_head"},
	"Material Request": {
		"validate": BUDGET_CHECK,
		"before_submit": BUDGET_CHECK,
		"on_submit": f"{LINKAGE}.on_material_request_update",
		"on_cancel": f"{LINKAGE}.on_material_request_update",
	},
	"Purchase Order": {
		"validate": BUDGET_CHECK,
		"before_submit": BUDGET_CHECK,
		"on_submit": f"{LINKAGE}.on_purchase_order_update",
		"on_cancel": [
			f"{LINKAGE}.on_purchase_order_update",
			"construction_boq.construction_boq.doctype.tender.tender.on_purchase_order_cancel",
		],
	},
	"Purchase Receipt": {
		"validate": "construction_boq.utils.budget.default_budget_heads",
		"on_submit": f"{LINKAGE}.on_purchase_receipt_update",
		"on_cancel": f"{LINKAGE}.on_purchase_receipt_update",
	},
	"Purchase Invoice": {
		"validate": "construction_boq.utils.budget.default_budget_heads",
		"on_submit": f"{LINKAGE}.on_purchase_invoice_update",
		"on_cancel": f"{LINKAGE}.on_purchase_invoice_update",
	},
	"Stock Entry": {
		"before_validate": f"{LINKAGE}.fill_boq_link_stock_entry",
		"validate": "construction_boq.utils.budget.default_budget_heads",
		"on_submit": f"{LINKAGE}.on_stock_entry_update",
		"on_cancel": f"{LINKAGE}.on_stock_entry_update",
	},
}

# Live budget alert on purchasing forms
doctype_js = {
	"BOQ": ["public/js/boq_payment_terms.js", "public/js/boq_sub_project.js"],
	"Project": "public/js/project_create_buttons.js",
	"Material Request": "public/js/budget_check.js",
	"Purchase Order": "public/js/budget_check.js",
}

# Keep stored Project Budget figures fresh (reports always compute live)
scheduler_events = {
	"hourly": ["construction_boq.utils.budget.refresh_all_budgets"],
}

# Website / Portal
# ----------------
# "My BOQs" in the portal sidebar for Customer users; pages in www/boq_portal/
# enforce their own check (a portal user only sees their own Customer's BOQs).
standard_portal_menu_items = [
	{"title": "My BOQs", "route": "/boq_portal", "reference_doctype": "BOQ", "role": "Customer"},
]

# Installation / Migration
# ------------------------
after_install = "construction_boq.install.after_install"
after_migrate = ["construction_boq.install.after_migrate", "construction_boq.utils.sub_project.ensure_fields", "construction_boq.utils.sub_project.ensure_boq_sub_project_link", "construction_boq.utils.sub_project.ensure_project_budget_fields"]

# Fixtures
# --------
fixtures = [
        {"dt": "Role", "filters": [["name", "in", [
                "BOQ Manager", "BOQ Estimator", "Site Engineer",
                "Budget Controller", "Tender Manager", "Document Controller", "Engineering Reviewer",
        ]]]},
        {"dt": "Custom Field", "or_filters": [["name", "=", "Budget Head-cost_center"], ["fieldname", "in", [
                "size_height", "size_width", "work_type",
                "scope_exclusions", "material_specification", "attn_designation", "attn_person",
                "consultant", "client_name_print", "project_description", "subject_line",
                "payment_terms_template", "payment_milestones", "sb_milestones",
                "ld_max_cap_percent", "ld_percent_per_week", "cb_payment_terms2",
                "retention_percent", "advance_percent", "sb_payment_terms", "payment_schedule_tab",
                "sub_project", "total_amount", "total_cost", "oh_amount", "oh_percent",
                "tender", "against_boq", "against_boq_item", "budget_head"
        ]]]},
        {"dt": "Accounting Dimension", "filters": [["name", "=", "Budget Head"]]},
        {"dt": "Property Setter", "filters": [["doc_type", "in", [
                "BOQ", "BOQ Item", "BOQ Revision", "RA Bill", "Project Budget", "Project Budget Revision",
                "Budget", "Estimate Component", "Quantity Budget"
        ]]]},
        {"dt": "Client Script", "filters": [["name", "in", [
                "Quotation-Form-Create-Buttons", "BOQ Payment Milestone Calc",
                "Project Budget Sub Project Autofill", "BOQ Sub Project Autofill",
                "BOQ Default Budget Head",
        ]]]},
        {"dt": "Print Format", "filters": [["name", "in", [
                "Impact Quotation Format", "BOQ Print Format", "BOQ Standard", "Estimate Work Format", "Job Order",
        ]]]},
]


# --- Project Revision wiring ---
_PR_HANDLER = "construction_boq.utils.revision.apply_project_revision"
for _dt in ("Material Request", "Purchase Order", "Purchase Receipt", "Purchase Invoice", "Stock Entry",
            "Sales Order", "Sales Invoice", "Delivery Note", "Journal Entry", "Payment Entry",
            "Timesheet", "Expense Claim", "BOQ", "Project Budget", "RA Bill", "Measurement Sheet", "Tender"):
    _ev = doc_events.setdefault(_dt, {})
    _cur = _ev.get("before_validate") or []
    if isinstance(_cur, str):
        _cur = [_cur]
    _ev["before_validate"] = [_PR_HANDLER] + list(_cur)

_am = globals().get("after_migrate") or []
if isinstance(_am, str):
    _am = [_am]
if "construction_boq.utils.revision.setup" not in _am:
    after_migrate = list(_am) + ["construction_boq.utils.revision.setup"]


# --- Project Revision auto-fill ---
_aij = globals().get("app_include_js") or []
if isinstance(_aij, str):
    _aij = [_aij]
app_include_js = list(_aij) + ["/assets/construction_boq/js/project_revision_fill.js"]


# --- Job Order print format fields ---
_am2 = globals().get("after_migrate") or []
if isinstance(_am2, str):
    _am2 = [_am2]
after_migrate = list(_am2) + ["construction_boq.utils.job_order.setup"]
