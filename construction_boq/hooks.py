from . import __version__ as app_version

app_name = "construction_boq"
app_title = "thinkNXG Estimate"
app_logo_url = "/assets/construction_boq/images/thinknxg-estimate-logo.svg"
add_to_apps_screen = [
	{
		"name": "construction_boq",
		"logo": "/assets/construction_boq/images/thinknxg-estimate-logo.svg",
		"title": "thinkNXG Estimate",
		"route": "/app/construction-boq",
	}
]
app_publisher = "Kreatao"
app_description = "BOQ, budgeting, tendering and engineering document control for construction on thinkNXG / thinkNXG ERP v16"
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
	"Estimate": "public/js/estimate_enhance.js",
	"Works Profile Template": ["public/js/estimate_enhance.js", "public/js/works_profile_template.js"],
	"Product Design": ["public/js/product_design_drag.js", "public/js/product_design.js"],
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
_fixtures_disabled = [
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
                "tender", "against_boq", "against_boq_item", "budget_head",
                "project_title", "lead",
                "project_deal_section", "project_deal_col", "project_contact_name", "project_contact_job_title",
                "project_contact_email", "tender_assignment_section", "tender_assignee", "tender_assignment_col",
                "tender_final_submission_date", "tender_finalization_date"
        ]]]},
        {"dt": "Accounting Dimension", "filters": [["name", "=", "Budget Head"]]},
        {"dt": "Property Setter", "filters": [["doc_type", "in", [
                "BOQ", "BOQ Item", "BOQ Revision", "RA Bill", "Project Budget", "Project Budget Revision",
                "Budget", "Estimate Component", "Quantity Budget"
        ]]]},
        {"dt": "Client Script", "filters": [["name", "in", [
                "Quotation-Form-Create-Buttons", "BOQ Payment Milestone Calc",
                "Project Budget Sub Project Autofill", "BOQ Sub Project Autofill",
                "BOQ Default Budget Head", "Lead-Form-Estimation",
        ]]]},
        {"dt": "Print Format", "filters": [["name", "in", [
                "Impact Quotation Format", "BOQ Print Format", "BOQ Standard", "Estimate Work Format", "Job Order",
                "Impact Purchase Order", "Estimate Quotation Format",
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


# --- BOM Item weight fields ---
_bev = doc_events.setdefault("BOM", {})
_bcur = _bev.get("before_validate") or []
if isinstance(_bcur, str):
    _bcur = [_bcur]
_bev["before_validate"] = list(_bcur) + ["construction_boq.utils.bom_item.set_total_weight"]

_am3 = globals().get("after_migrate") or []
if isinstance(_am3, str):
    _am3 = [_am3]
after_migrate = list(_am3) + ["construction_boq.utils.bom_item.setup"]

_aij3 = globals().get("app_include_js") or []
if isinstance(_aij3, str):
    _aij3 = [_aij3]
app_include_js = list(_aij3) + ["/assets/construction_boq/js/bom_item_weight.js"]


# --- BOM row amount: total weight x rate ---
_ovr = globals().get("override_doctype_class") or {}
override_doctype_class = dict(_ovr, **{"BOM": "construction_boq.overrides.bom.ConstructionBOM"})


# --- BOM Item width / height ---
_am4 = globals().get("after_migrate") or []
if isinstance(_am4, str):
    _am4 = [_am4]
after_migrate = list(_am4) + ["construction_boq.utils.bom_item.setup_size"]


# --- Project Budget from a BOM ---
_dbom = doc_events.setdefault("BOM", {})
_c1 = _dbom.get("before_validate") or []
if isinstance(_c1, str):
    _c1 = [_c1]
_dbom["before_validate"] = list(_c1) + ["construction_boq.utils.bom_budget.validate_bom"]

_dpb = doc_events.setdefault("Project Budget", {})
_c2 = _dpb.get("validate") or []
if isinstance(_c2, str):
    _c2 = [_c2]
_dpb["validate"] = list(_c2) + ["construction_boq.utils.bom_budget.validate_budget_source"]

_am5 = globals().get("after_migrate") or []
if isinstance(_am5, str):
    _am5 = [_am5]
after_migrate = list(_am5) + ["construction_boq.utils.bom_budget.setup"]

_aij5 = globals().get("app_include_js") or []
if isinstance(_aij5, str):
    _aij5 = [_aij5]
app_include_js = list(_aij5) + ["/assets/construction_boq/js/bom_budget.js"]


# --- Door and window schedule fields ---
_am7 = globals().get("after_migrate") or []
if isinstance(_am7, str):
    _am7 = [_am7]
after_migrate = list(_am7) + ["construction_boq.utils.qty_sheet.setup"]


# --- Sales Order next-step buttons and default columns ---
_aij8 = globals().get("app_include_js") or []
if isinstance(_aij8, str):
    _aij8 = [_aij8]
app_include_js = list(_aij8) + ["/assets/construction_boq/js/sales_steps.js"]


# --- Work Order: link to the Sales Order row of the same project and item ---
_dwo = doc_events.setdefault("Work Order", {})
_c9 = _dwo.get("before_validate") or []
if isinstance(_c9, str):
    _c9 = [_c9]
_dwo["before_validate"] = list(_c9) + ["construction_boq.utils.sales_steps.link_sales_order"]


# --- Door Window Schedule report: default print format ---
_am9 = globals().get("after_migrate") or []
if isinstance(_am9, str):
    _am9 = [_am9]
after_migrate = list(_am9) + ["construction_boq.utils.report_print.set_default"]


# --- Door window schedule layout (runs last so it wins) ---
_am9 = globals().get("after_migrate") or []
if isinstance(_am9, str):
    _am9 = [_am9]
after_migrate = list(_am9) + ["construction_boq.utils.dws_layout.setup"]


# --- Rate fetch from Item Price in BOQ and Estimate rows ---
_aij10 = globals().get("app_include_js") or []
if isinstance(_aij10, str):
    _aij10 = [_aij10]
app_include_js = list(_aij10) + ["/assets/construction_boq/js/item_rate_fetch.js"]


# --- Quotation from Estimate: one line per work ---
_am11 = globals().get("after_migrate") or []
if isinstance(_am11, str):
    _am11 = [_am11]
after_migrate = list(_am11) + ["construction_boq.utils.estimate_quotation.setup"]


# --- Table column layouts (applied only where a user has none saved) ---
_am14 = globals().get("after_migrate") or []
if isinstance(_am14, str):
    _am14 = [_am14]
after_migrate = list(_am14) + ["construction_boq.utils.grid_layout.apply"]


# --- Estimate table column layouts, re-applied after every migrate ---
_am_eg = globals().get("after_migrate") or []
if isinstance(_am_eg, str):
    _am_eg = [_am_eg]
after_migrate = list(_am_eg) + ["construction_boq.utils.estimate_grid.apply"]


# --- Lead > Estimate > Quotation > Project flow ---
_est_lf = doc_events.setdefault("Estimate", {})
_c_lf = _est_lf.get("on_update") or []
if isinstance(_c_lf, str):
    _c_lf = [_c_lf]
_est_lf["on_update"] = list(_c_lf) + []

_am_lf = globals().get("after_migrate") or []
if isinstance(_am_lf, str):
    _am_lf = [_am_lf]
after_migrate = list(_am_lf) + ["construction_boq.utils.lead_setup.apply"]


# --- Create buttons on a Lead: a new customer's Lead becomes a Prospect first ---
_owm_lf = globals().get("override_whitelisted_methods") or {}
_owm_lf.update({
    "erpnext.crm.doctype.lead.lead.make_quotation": "construction_boq.utils.lead_flow.lead_make_quotation",
    "erpnext.crm.doctype.lead.lead.make_opportunity": "construction_boq.utils.lead_flow.lead_make_opportunity",
    "erpnext.crm.doctype.lead.lead.make_customer": "construction_boq.utils.lead_flow.lead_make_customer",
})
override_whitelisted_methods = _owm_lf


# --- Lead saved with an existing Customer: add it to that Customer's Prospect ---
_lead_ev = doc_events.setdefault("Lead", {})
_lead_cur = _lead_ev.get("on_update") or []
if isinstance(_lead_cur, str):
    _lead_cur = [_lead_cur]
_lead_ev["on_update"] = list(_lead_cur) + ["construction_boq.utils.lead_flow.append_lead_to_customer_prospect"]


# --- Product Designer: drawing helper for print formats ---
jinja = {"methods": ["construction_boq.utils.product_design.product_design_svg"]}


# --- Phase 5: production (custom fields on BOM / Work Order / Job Card / Operation, Job Card instructions) ---
after_migrate = list(globals().get("after_migrate") or []) + ["construction_boq.utils.production.setup"]
doc_events.setdefault("Job Card", {})["before_validate"] = "construction_boq.utils.production.job_card_fill"
doctype_js["Job Card"] = "public/js/job_card_production.js"
doctype_js["Fabrication Inspection"] = "public/js/fabrication_inspection.js"


# --- Phase 7: sales -> production -> dispatch -> installation ---
after_migrate = list(globals().get("after_migrate") or []) + ["construction_boq.utils.sales_flow.setup"]
doc_events.setdefault("Delivery Note", {})["before_submit"] = "construction_boq.utils.sales_flow.delivery_note_gate"
doc_events.setdefault("Installation Note", {})["before_validate"] = "construction_boq.utils.sales_flow.installation_prefill"
doc_events["Installation Note"]["before_submit"] = "construction_boq.utils.sales_flow.installation_gate"
doctype_js["Sales Order"] = "public/js/sales_order_production.js"

# --- Phase 8: login page branding ---
website_context = dict(globals().get("website_context") or {}, splash_image="/assets/construction_boq/images/thinknxg-estimate-logo.svg")


# --- Phase 9: costing, catalogue import, customer portal ---
after_migrate = list(globals().get("after_migrate") or []) + ["construction_boq.utils.product_costing.setup"]
doctype_list_js = dict(globals().get("doctype_list_js") or {}, Profile="public/js/profile_list.js")
standard_portal_menu_items = list(globals().get("standard_portal_menu_items") or []) + [
	{"title": "My Window & Door Orders", "route": "/window_orders", "reference_doctype": "Sales Order", "role": "Customer"}]

# --- Shared bulk item picker (Estimate and Works Profile Template) ---
app_include_js = list(globals().get("app_include_js") or []) + ["/assets/construction_boq/js/item_picker.js"]

# --- Catalogue import (Profile, Glass Type; CSV or Excel) ---
app_include_js = list(globals().get("app_include_js") or []) + ["/assets/construction_boq/js/catalogue_ui.js"]
doctype_list_js = dict(globals().get("doctype_list_js") or {}, **{"Glass Type": "public/js/glass_type_list.js"})

# --- Component / hardware set / cutting rule / supplier price import menus ---
doctype_list_js = dict(globals().get("doctype_list_js") or {}, **{d: "public/js/component_import_list.js" for d in ("Item", "Hardware Set", "Cutting Rule Template", "Item Price")})

after_migrate = list(globals().get("after_migrate") or []) + ["construction_boq.utils.branding.setup"]
after_migrate = list(globals().get("after_migrate") or []) + ["construction_boq.utils.optional_fields.setup"]

doc_events.setdefault("Item", {}).update({
	"validate": "construction_boq.utils.item_profile.validate_item", "on_update": "construction_boq.utils.item_profile.save_profile",
	"onload": "construction_boq.utils.item_profile.load_profile", "on_trash": "construction_boq.utils.item_profile.item_trash"})
doctype_js["Item"] = "public/js/item_profile.js"
