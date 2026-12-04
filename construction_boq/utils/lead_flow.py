import frappe
from frappe import _


def lead_customer(lead):
    """The existing Customer of a Lead: the one chosen in its Customer field, else the one made from it."""
    chosen = lead.get("customer")
    if chosen and frappe.db.exists("Customer", chosen):
        return chosen
    if not lead.get("name"):
        return None
    return frappe.db.get_value("Customer", {"lead_name": lead.get("name")}, "name")


def prospect_from_lead(lead):
    """The Prospect this Lead belongs to, otherwise a Prospect named after its organization (reused if it exists)."""
    prospect = frappe.db.get_value("Prospect Lead", {"lead": lead.name, "parenttype": "Prospect"}, "parent")
    if prospect:
        return prospect
    leads_table = next(df.fieldname for df in frappe.get_meta("Prospect").get_table_fields() if df.options == "Prospect Lead")
    name = lead.get("company_name") or lead.get("lead_name") or lead.name
    if frappe.db.exists("Prospect", name):
        doc = frappe.get_doc("Prospect", name)
        doc.append(leads_table, {"lead": lead.name})
        doc.save(ignore_permissions=True)
    else:
        doc = frappe.new_doc("Prospect")
        doc.company_name = name
        for field in ("territory", "industry", "market_segment", "no_of_employees", "website", "company"):
            if doc.meta.has_field(field) and lead.get(field):
                doc.set(field, lead.get(field))
        if doc.meta.has_field("customer_group") and not doc.get("customer_group"):
            doc.customer_group = frappe.db.get_single_value("Selling Settings", "customer_group")
        doc.append(leads_table, {"lead": lead.name})
        doc.insert(ignore_permissions=True)
    return doc.name


def party_for_estimate(est):
    """(quotation_to, party) for a quotation made from an Estimate. A Lead that has a Customer is always
    quoted to that Customer; a new Lead is quoted to its Prospect."""
    if est.get("lead") and frappe.db.exists("Lead", est.lead):
        lead = frappe.get_doc("Lead", est.lead)
        customer = lead_customer(lead)
        if customer:
            return "Customer", customer
        return "Prospect", est.get("prospect") or prospect_from_lead(lead)
    if est.get("customer"):
        return "Customer", est.customer
    return "Customer", None


def link_estimate_party(doc, method=None):
    """Estimate saved for a Lead: an existing Customer stays a Customer, a new customer becomes a Prospect."""
    if not doc.get("lead") or doc.get("customer") or doc.get("prospect"):
        return
    lead = frappe.get_doc("Lead", doc.lead)
    customer = lead_customer(lead)
    if customer:
        doc.db_set("customer", customer, update_modified=False)
    else:
        doc.db_set("prospect", prospect_from_lead(lead), update_modified=False)


@frappe.whitelist()
def make_customer_from_quotation(quotation):
    """Create > Project or BOQ from a quotation made to a Prospect: the Prospect becomes a Customer first.
    The Customer already made from the Lead is reused, so there is never a second one."""
    q = frappe.get_doc("Quotation", quotation)
    q.check_permission("read")
    if q.quotation_to == "Customer":
        return q.party_name
    lead = q.get("lead")
    if lead and frappe.db.exists("Lead", lead):
        existing = lead_customer(frappe.get_doc("Lead", lead))
        if existing:
            return existing
    frappe.has_permission("Customer", "create", throw=True)
    make_customer = frappe.get_attr("erpnext.selling.doctype.quotation.quotation._make_customer")
    customer = make_customer(q.name)
    if not customer:
        frappe.throw(_("A Customer could not be created from quotation {0}.").format(q.name))
    if lead and frappe.db.exists("Lead", lead) and not frappe.db.get_value("Lead", lead, "customer"):
        frappe.db.set_value("Lead", lead, "customer", customer.name, update_modified=False)
    return customer.name


LEAD_MODULE = "erpnext.crm.doctype.lead.lead."


def _ensure_party(lead_name):
    """A Lead with a Customer keeps it; a new customer's Lead gets its Prospect (made now if missing)."""
    lead = frappe.get_doc("Lead", lead_name)
    customer = lead_customer(lead)
    if customer:
        return lead, "Customer", customer
    return lead, "Prospect", prospect_from_lead(lead)


@frappe.whitelist()
def lead_make_quotation(source_name, target_doc=None):
    lead, party_type, party = _ensure_party(source_name)
    doc = frappe.get_attr(LEAD_MODULE + "make_quotation")(source_name, target_doc)
    doc.quotation_to = party_type
    doc.party_name = party
    doc.customer_name = (frappe.db.get_value("Customer", party, "customer_name") if party_type == "Customer" else party) or party
    if doc.meta.has_field("lead"):
        doc.lead = source_name
    if doc.meta.has_field("project_title") and lead.get("project_title"):
        doc.project_title = lead.project_title
    return doc


@frappe.whitelist()
def lead_make_opportunity(source_name, target_doc=None):
    lead, party_type, party = _ensure_party(source_name)
    doc = frappe.get_attr(LEAD_MODULE + "make_opportunity")(source_name, target_doc)
    if doc.meta.has_field("opportunity_from") and doc.meta.has_field("party_name"):
        doc.opportunity_from = party_type
        doc.party_name = party
    return doc


@frappe.whitelist()
def lead_make_customer(source_name, target_doc=None):
    lead = frappe.get_doc("Lead", source_name)
    existing = lead_customer(lead)
    if existing:
        frappe.throw(_("Customer {0} already exists for this Lead. Use it instead of creating another one.").format(existing))
    prospect_from_lead(lead)
    return frappe.get_attr(LEAD_MODULE + "make_customer")(source_name, target_doc)


@frappe.whitelist()
def prospect_for_lead(lead):
    """Create > Estimation on a Lead: an existing Customer is kept, a new customer's Lead becomes a Prospect."""
    doc = frappe.get_doc("Lead", lead)
    doc.check_permission("read")
    customer = lead_customer(doc)
    if customer:
        return {"customer": customer, "prospect": None}
    return {"customer": None, "prospect": prospect_from_lead(doc)}


def append_lead_to_customer_prospect(doc, method=None):
    """Lead saved with an existing Customer: add the Lead to the leads table of the Prospect linked to that Customer."""
    customer = doc.get("customer")
    if not customer or not frappe.db.exists("Customer", customer):
        return
    if frappe.db.exists("Prospect Lead", {"lead": doc.name, "parenttype": "Prospect"}):
        return
    meta = frappe.get_meta("Customer")
    fields = [f for f in ("prospect_name", "lead_name") if meta.has_field(f)]
    if not fields:
        return
    cust = frappe.db.get_value("Customer", customer, fields, as_dict=True) or {}
    prospect = cust.get("prospect_name")
    if not prospect and cust.get("lead_name"):
        prospect = frappe.db.get_value("Prospect Lead", {"lead": cust.get("lead_name"), "parenttype": "Prospect"}, "parent")
    if not prospect or not frappe.db.exists("Prospect", prospect):
        return
    leads_table = next(df.fieldname for df in frappe.get_meta("Prospect").get_table_fields() if df.options == "Prospect Lead")
    p = frappe.get_doc("Prospect", prospect)
    p.append(leads_table, {"lead": doc.name})
    p.save(ignore_permissions=True)
