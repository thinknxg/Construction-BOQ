import json
import frappe

NEW_FIELDS = [
    {"fieldname": "nxg_lead_date", "fieldtype": "Date", "label": "Date", "insert_after": "fax"},
    {"fieldname": "nxg_contact_sb", "fieldtype": "Section Break", "label": "Contact Person", "insert_after": "last_name"},
    {"fieldname": "nxg_owner_sb", "fieldtype": "Section Break", "label": "Lead Owner Details", "insert_after": "tender_finalization_date"},
    {"fieldname": "nxg_owner_salutation", "fieldtype": "Link", "label": "Salutation", "options": "Salutation", "insert_after": "nxg_owner_sb"},
    {"fieldname": "nxg_owner_job_title", "fieldtype": "Data", "label": "Job Title", "insert_after": "nxg_owner_salutation"},
    {"fieldname": "nxg_owner_cb", "fieldtype": "Column Break", "insert_after": "nxg_owner_job_title"},
    {"fieldname": "nxg_owner_first_name", "fieldtype": "Data", "label": "First Name", "fetch_from": "lead_owner.first_name", "insert_after": "nxg_owner_cb"},
    {"fieldname": "nxg_owner_email", "fieldtype": "Data", "label": "Email", "options": "Email", "fetch_from": "lead_owner.email", "insert_after": "nxg_owner_first_name"},
    {"fieldname": "nxg_owner_cb2", "fieldtype": "Column Break", "insert_after": "nxg_owner_email"},
    {"fieldname": "nxg_owner_middle_name", "fieldtype": "Data", "label": "Middle Name", "fetch_from": "lead_owner.middle_name", "insert_after": "nxg_owner_cb2"},
    {"fieldname": "nxg_owner_ext", "fieldtype": "Data", "label": "Extension", "insert_after": "nxg_owner_middle_name"},
    {"fieldname": "nxg_owner_cb3", "fieldtype": "Column Break", "insert_after": "nxg_owner_ext"},
    {"fieldname": "nxg_owner_last_name", "fieldtype": "Data", "label": "Last Name", "fetch_from": "lead_owner.last_name", "insert_after": "nxg_owner_cb3"},
]

HIDDEN = [
    "contact_info_tab", "type", "gender", "request_type", "unsubscribed", "blog_subscriber",
    "utm_campaign", "utm_medium", "utm_content", "industry", "market_segment", "no_of_employees",
    "annual_revenue", "qualification_status", "qualified_on", "qualified_by",
]

ORDER = [
    "organization_section", "naming_series", "customer", "company_name", "column_break_31", "nxg_lead_date",
    "territory", "fax", "address_section", "address_html", "column_break_38", "city", "state", "country",
    "column_break2", "contact_html", "nxg_contact_sb", "salutation", "job_title", "whatsapp_no",
    "column_break_1", "first_name", "mobile_no", "email_id", "column_break_20", "middle_name", "phone",
    "website", "column_break_16", "last_name", "phone_ext", "lead_name", "contact_info_tab",
    "project_deal_section", "project_title", "project_deal_col", "status", "utm_source",
    "project_contact_name", "project_contact_job_title", "project_contact_email",
    "tender_assignment_section", "lead_owner", "tender_assignee", "tender_assignment_col",
    "tender_final_submission_date", "tender_finalization_date",
    "nxg_owner_sb", "nxg_owner_salutation", "nxg_owner_job_title", "nxg_owner_cb", "nxg_owner_first_name",
    "nxg_owner_email", "nxg_owner_cb2", "nxg_owner_middle_name", "nxg_owner_ext", "nxg_owner_cb3",
    "nxg_owner_last_name",
    "gender", "type", "request_type", "col_break123", "no_of_employees", "column_break_28", "annual_revenue",
    "industry", "market_segment", "utm_analytics_section", "utm_medium", "column_break_gkxo", "utm_campaign",
    "utm_content", "qualification_tab", "qualification_status", "column_break_64", "qualified_by",
    "qualified_on", "other_info_tab", "company", "column_break_22", "language", "image", "title",
    "column_break_50", "disabled", "unsubscribed", "blog_subscriber", "activities_tab", "open_activities_html",
    "all_activities_section", "all_activities_html", "notes_tab", "notes_html", "notes", "dashboard_tab",
]

QUOTATION_JS = """
frappe.ui.form.on('Quotation', {
        refresh: function(frm) {
                if (frm.doc.docstatus !== 1) return;

                var go = function(doctype) {
                        var open = function(customer) {
                                frappe.new_doc(doctype, { customer: customer, company: frm.doc.company });
                        };
                        if (frm.doc.quotation_to === 'Customer') {
                                open(frm.doc.party_name);
                        } else if (frm.doc.quotation_to === 'Prospect') {
                                frappe.call({
                                        method: 'construction_boq.utils.lead_flow.make_customer_from_quotation',
                                        args: { quotation: frm.doc.name },
                                        freeze: true,
                                        freeze_message: __('Creating Customer...'),
                                        callback: function(r) { if (r.message) open(r.message); }
                                });
                        } else {
                                open(null);
                        }
                };

                frm.add_custom_button(__('Project'), function() { go('Project'); }, __('Create'));
                frm.add_custom_button(__('BOQ'), function() { go('BOQ'); }, __('Create'));
        }
});
"""


def _quotation_script():
    name = "Quotation-Form-Create-Buttons"
    if frappe.db.exists("Client Script", name):
        frappe.db.set_value("Client Script", name, {"script": QUOTATION_JS, "enabled": 1})
    else:
        doc = frappe.get_doc({"doctype": "Client Script", "dt": "Quotation", "view": "Form", "enabled": 1, "script": QUOTATION_JS})
        doc.__newname = name
        doc.insert(ignore_permissions=True)


def _upsert(field, prop, value, ptype, form=False):
    """Save one Property Setter on Lead. form=True is for form-level properties such as field_order."""
    filters = {"doc_type": "Lead", "property": prop}
    if form:
        filters["doctype_or_field"] = "DocType"
    else:
        filters["field_name"] = field
    name = frappe.db.get_value("Property Setter", filters)
    if name:
        frappe.db.set_value("Property Setter", name, {"value": value, "property_type": ptype})
        return
    doc = {"doctype": "Property Setter", "doc_type": "Lead", "property": prop, "value": value, "property_type": ptype,
           "doctype_or_field": "DocType" if form else "DocField"}
    if not form:
        doc["field_name"] = field
    frappe.get_doc(doc).insert(ignore_permissions=True)


LEAD_ORG_JS = """
frappe.ui.form.on('Lead', {
        customer: function(frm) {
                if (!frm.doc.customer) return;
                frappe.db.get_value('Customer', frm.doc.customer, 'customer_name').then(function(r) {
                        var n = r.message && r.message.customer_name;
                        if (n) frm.set_value('company_name', n);
                });
        }
});
"""


def _lead_org_script():
    name = "Lead Organization from Customer"
    if frappe.db.exists("Client Script", name):
        frappe.db.set_value("Client Script", name, {"script": LEAD_ORG_JS, "enabled": 1})
    else:
        doc = frappe.get_doc({"doctype": "Client Script", "dt": "Lead", "view": "Form", "enabled": 1, "script": LEAD_ORG_JS})
        doc.__newname = name
        doc.insert(ignore_permissions=True)


LEAD_ESTIMATION_JS = """
frappe.ui.form.on('Lead', {
        refresh: function(frm) {
                if (frm.is_new()) return;
                frm.add_custom_button(__('Estimation'), function() {
                        var go = function() {
                                frappe.call({
                                        method: 'construction_boq.utils.lead_flow.prospect_for_lead',
                                        args: { lead: frm.doc.name },
                                        freeze: true,
                                        freeze_message: __('Creating Prospect...'),
                                        callback: function(r) {
                                                var m = r.message || {};
                                                frappe.new_doc('Estimate', {
                                                        lead: frm.doc.name,
                                                        project_title: frm.doc.project_title || '',
                                                        customer: m.customer || '',
                                                        prospect: m.prospect || ''
                                                });
                                        }
                                });
                        };
                        if (frm.is_dirty()) { frm.save().then(go); } else { go(); }
                }, __('Create'));
        },
        onload: function(frm) {
                if (frm.is_new() && !frm.doc.tender_assignee && frm.doc.lead_owner) {
                        frm.set_value('tender_assignee', frm.doc.lead_owner);
                }
        },
        lead_owner: function(frm) {
                if (!frm.doc.tender_assignee && frm.doc.lead_owner) {
                        frm.set_value('tender_assignee', frm.doc.lead_owner);
                }
        }
});
"""


def _lead_estimation_script():
    name = "Lead-Form-Estimation"
    if frappe.db.exists("Client Script", name):
        frappe.db.set_value("Client Script", name, {"script": LEAD_ESTIMATION_JS, "enabled": 1})
    else:
        doc = frappe.get_doc({"doctype": "Client Script", "dt": "Lead", "view": "Form", "enabled": 1, "script": LEAD_ESTIMATION_JS})
        doc.__newname = name
        doc.insert(ignore_permissions=True)


def apply():
    """Runs after every migrate: Lead form arrangement, Lead Owner Details fields and the Quotation Create buttons."""
    for f in NEW_FIELDS:
        if not frappe.db.exists("Custom Field", "Lead-" + f["fieldname"]):
            frappe.get_doc(dict(f, doctype="Custom Field", dt="Lead")).insert(ignore_permissions=True)
    frappe.clear_cache(doctype="Lead")
    meta = frappe.get_meta("Lead", cached=False)

    props = [("organization_section", "label", "Organization Details", "Data"),
             ("customer", "label", "Customer", "Data"),
             ("customer", "depends_on", "", "Data"),
             ("customer", "read_only", "0", "Check"),
             ("customer", "hidden", "0", "Check")]
    props += [(n, "hidden", "1", "Check") for n in HIDDEN]
    for fieldname, prop, value, ptype in props:
        if meta.has_field(fieldname):
            _upsert(fieldname, prop, value, ptype)

    existing = [df.fieldname for df in meta.fields]
    wanted = [n for n in ORDER if n in existing]
    rest = [n for n in existing if n not in wanted]
    frappe.db.sql("delete from `tabProperty Setter` where doc_type = 'Lead' and property = 'field_order' and doctype_or_field != 'DocType'")
    _upsert(None, "field_order", json.dumps(wanted + rest), "Data", form=True)

    _quotation_script()
    _lead_estimation_script()
    _lead_org_script()
    frappe.clear_cache(doctype="Lead")
    frappe.db.commit()
